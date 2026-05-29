import csv
import json
import os
import re
from datetime import date, datetime, timedelta
from urllib.parse import urljoin

import scrapy


class ZhaobiaoSpider(scrapy.Spider):
    name = "zhaobiao"
    allowed_domains = ["www.ggzy.gov.cn"]

    list_api = "https://www.ggzy.gov.cn/information/pubTradingInfo/getTradList"
    list_page = "https://www.ggzy.gov.cn/deal/dealList.html"
    city_data_url = "https://www.ggzy.gov.cn/data/area.js"
    null_value = "null"
    default_page_limit = 50

    custom_settings = {
        "ROBOTSTXT_OBEY": False,
        "CONCURRENT_REQUESTS": 4,
        "DOWNLOAD_DELAY": 0.6,
        "RETRY_TIMES": 3,
        "LOG_LEVEL": "INFO",
        "WARN_ON_GENERATOR_RETURN_VALUE": False,
        "DEFAULT_REQUEST_HEADERS": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            "Referer": list_page,
            "Origin": "https://www.ggzy.gov.cn",
        },
    }

    headers = [
        "标题",
        "搜索关键词",
        "招标日期",
        "金额信息",
        "招标单位或招标人",
        "中标单位或供应商",
        "代理机构",
        "项目编号",
        "数据来源",
        "业务类型",
        "信息类型",
        "行业类型",
        "省份",
        "城市",
        "交易平台",
        "详情页链接",
        "原文链接",
        "PDF文件链接",
        "附件链接",
        "正文摘要",
        "抓取时间",
    ]

    sources = {
        "1": "省平台",
        "2": "央企招投标",
        "6": "商务部",
        "3": "财政部",
        "4": "自然资源部",
        "5": "国资委",
    }

    provinces = {
        "110000": "北京市",
        "120000": "天津市",
        "130000": "河北省",
        "140000": "山西省",
        "150000": "内蒙古自治区",
        "210000": "辽宁省",
        "220000": "吉林省",
        "230000": "黑龙江省",
        "310000": "上海市",
        "320000": "江苏省",
        "330000": "浙江省",
        "340000": "安徽省",
        "350000": "福建省",
        "360000": "江西省",
        "370000": "山东省",
        "410000": "河南省",
        "420000": "湖北省",
        "430000": "湖南省",
        "440000": "广东省",
        "450000": "广西壮族自治区",
        "460000": "海南省",
        "500000": "重庆市",
        "510000": "四川省",
        "520000": "贵州省",
        "530000": "云南省",
        "540000": "西藏自治区",
        "610000": "陕西省",
        "620000": "甘肃省",
        "630000": "青海省",
        "640000": "宁夏回族自治区",
        "650000": "新疆维吾尔自治区",
        "660000": "新疆生产建设兵团",
    }

    bid_stages = {
        "1": ["0101", "0201", "0301", "0401", "0501", "2101", "2201", "2302", "2402", "2501", "9001"],
        "2": ["0101"],
        "6": ["0101"],
        "3": ["0201"],
        "4": ["0301", "0401"],
        "5": ["0501"],
    }

    win_stages = {
        "1": ["0104", "0202", "0203", "0302", "0402", "0502", "2102", "2202", "2502", "9002"],
        "2": ["0104"],
        "6": ["0104"],
        "3": ["0203"],
        "4": ["0302", "0402"],
        "5": ["0502"],
    }

    win_keywords = (
        "中标",
        "成交",
        "结果公告",
        "结果公示",
        "交易结果",
        "评标结果",
        "候选人",
        "竞得",
        "出让结果",
        "采购合同",
    )

    intent_keywords = (
        "采购意向",
        "意向公告",
        "意向公开",
        "采购需求",
        "需求公告",
        "需求公示",
        "需求征集",
        "招标计划",
        "采购计划",
        "项目预告",
        "招标预告",
        "采购预告",
        "征集意向",
    )

    bid_keywords = (
        "招标公告",
        "资格预审",
        "采购公告",
        "采购/资审公告",
        "磋商公告",
        "谈判公告",
        "询价公告",
        "竞价公告",
        "出让公告",
        "交易公告",
        "公告信息",
        "挂牌披露",
        "挂牌出让",
        "拍卖公告",
        "征集公告",
    )

    buyer_keywords = (
        "招标人",
        "招标人名称",
        "招标单位",
        "招标单位名称",
        "采购人",
        "采购人名称",
        "采购单位",
        "采购单位名称",
        "买方",
        "发包人",
        "出让人",
        "出让单位",
        "转让方",
        "转让单位",
        "项目单位",
        "建设单位",
        "项目法人",
        "产权单位",
        "委托单位",
        "委托人",
        "业主单位",
    )

    supplier_keywords = (
        "中标人",
        "中标单位",
        "中标供应商",
        "中标供应商名称",
        "成交人",
        "成交单位",
        "成交供应商",
        "成交供应商名称",
        "供应商名称",
        "供应商",
        "投标商名称",
        "投标人名称",
        "投标单位",
        "承包商",
        "第一中标候选人",
        "第一成交候选人",
        "中标候选人",
        "成交候选人",
        "竞得人",
        "受让方",
        "承包人",
    )

    money_keywords = (
        "金额",
        "预算金额",
        "项目预算",
        "采购预算",
        "预算价",
        "最高限价",
        "最高投标限价",
        "招标控制价",
        "控制价",
        "合同金额",
        "中标金额",
        "中标（成交）金额",
        "中标(成交)金额",
        "成交金额",
        "中标价",
        "中标价格",
        "成交价",
        "成交价格",
        "投标报价",
        "报价",
        "交易价格",
        "挂牌价",
        "挂牌价格",
        "评估价",
        "出租底价",
        "转让底价",
        "租金",
        "起始价",
        "出让金额",
        "成交总价",
        "总价",
        "价款",
    )

    agency_keywords = (
        "代理机构",
        "代理机构名称",
        "招标代理",
        "招标代理机构",
        "招标代理机构名称",
        "采购代理",
        "采购代理机构",
        "采购代理机构名称",
        "代理公司",
        "代理单位",
        "招标机构",
    )

    project_code_keywords = (
        "项目编号",
        "招标项目编号",
        "采购项目编号",
        "招标编号",
        "采购编号",
        "项目代码",
        "项目编码",
        "交易编号",
        "标段编号",
        "标的编号",
        "公告编号",
        "合同编号",
    )

    def __init__(
        self,
        start_date=None,
        end_date=None,
        max_pages=None,
        output_dir=".",
        source_types=None,
        stage_codes=None,
        page_limit=None,
        search_keywords=None,
        *args,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        today = date.today()
        self.start_date = start_date or (today - timedelta(days=10)).isoformat()
        self.end_date = end_date or (today + timedelta(days=1)).isoformat()
        self.max_pages = int(max_pages) if max_pages else None
        self.page_limit = int(page_limit) if page_limit else self.default_page_limit
        self.output_dir = output_dir.rstrip("/\\") or "."
        os.makedirs(self.output_dir, exist_ok=True)
        self.selected_source_types = self._split_arg(source_types)
        self.selected_stage_codes = self._split_arg(stage_codes)
        self.search_keywords = self._split_keywords(search_keywords or "数字化 档案、库房")

        self.csv_files = []
        self.csv_paths = {}
        self.csv_writers = {
            "招标": self._create_csv_writer("招标信息"),
            "中标": self._create_csv_writer("中标信息"),
            "意向公告": self._create_csv_writer("意向公告信息"),
        }
        self.bid_count = 0
        self.win_count = 0
        self.intent_count = 0
        self.seen_detail_urls = set()
        self.city_map = {}

    def _create_csv_writer(self, file_title):
        path = os.path.join(self.output_dir, f"{file_title}.csv")
        try:
            file_obj = open(path, "w", encoding="utf-8-sig", newline="")
        except PermissionError:
            path = os.path.join(self.output_dir, f"{file_title}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
            file_obj = open(path, "w", encoding="utf-8-sig", newline="")
            self.logger.warning("目标 CSV 可能正在被打开，已改存为：%s", path)
        writer = csv.DictWriter(file_obj, fieldnames=self.headers, extrasaction="ignore")
        writer.writeheader()
        file_obj.flush()
        self.csv_files.append(file_obj)
        self.csv_paths[file_title] = path
        return writer

    async def start(self):
        yield scrapy.Request(
            url=self.city_data_url,
            callback=self.parse_area,
            dont_filter=True,
        )

    def parse_area(self, response):
        self.city_map = self._parse_city_map(response.text)
        if self.city_map:
            self.logger.info("已加载城市编码：%s 个省级分组", len(self.city_map))
        else:
            self.logger.warning("城市编码加载失败，将跳过城市拆分")
        yield from self._iter_start_requests()

    def _parse_city_map(self, text):
        match = re.search(r"var\s+cityJson\s*=\s*(\{.*?\})\s*;?\s*$", text, re.S)
        if not match:
            return {}
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            return {}

    def _iter_start_requests(self):
        self.logger.info("爬取时间范围：%s 至 %s", self.start_date, self.end_date)
        if self.search_keywords:
            self.logger.info("关键词检索：%s", "、".join(self.search_keywords))
            for keyword in self.search_keywords:
                yield self._build_list_request(
                    None,
                    "全国平台关键词搜索",
                    None,
                    "招标",
                    1,
                    self.start_date,
                    self.end_date,
                    search_keyword=keyword,
                )
            return

        for source_type, source_name in self.sources.items():
            if self.selected_source_types and source_type not in self.selected_source_types:
                continue
            for stage in self.bid_stages.get(source_type, []):
                if self.selected_stage_codes and stage not in self.selected_stage_codes:
                    continue
                yield self._build_list_request(source_type, source_name, stage, "招标", 1, self.start_date, self.end_date)
            for stage in self.win_stages.get(source_type, []):
                if self.selected_stage_codes and stage not in self.selected_stage_codes:
                    continue
                yield self._build_list_request(source_type, source_name, stage, "中标", 1, self.start_date, self.end_date)

    def _split_arg(self, value):
        if not value:
            return set()
        return {part.strip() for part in str(value).split(",") if part.strip()}

    def _split_keywords(self, value):
        if not value:
            return []
        keywords = [
            part.strip()
            for part in re.split(r"[,，、;；\s]+", str(value))
            if part.strip()
        ]
        return list(dict.fromkeys(keywords))

    def _build_list_request(
        self,
        source_type,
        source_name,
        stage,
        default_kind,
        page_number,
        time_begin,
        time_end,
        province_code=None,
        province_name=None,
        city_code=None,
        city_name=None,
        search_keyword=None,
    ):
        formdata = {
            "DEAL_TIME": "06",
            "TIMEBEGIN": time_begin,
            "TIMEEND": time_end,
            "PAGENUMBER": str(page_number),
        }
        if source_type:
            formdata["SOURCE_TYPE"] = source_type
        if stage:
            formdata["DEAL_CLASSIFY"] = stage[:2]
            formdata["DEAL_STAGE"] = stage
        if province_code:
            formdata["DEAL_PROVINCE"] = province_code
        if city_code:
            formdata["DEAL_CITY"] = city_code
        if search_keyword:
            formdata["FINDTXT"] = search_keyword
        return scrapy.FormRequest(
            url=self.list_api,
            method="POST",
            formdata=formdata,
            callback=self.parse_list,
            dont_filter=True,
            meta={
                "source_type": source_type,
                "source_name": source_name,
                "stage": stage,
                "default_kind": default_kind,
                "page_number": page_number,
                "time_begin": time_begin,
                "time_end": time_end,
                "province_code": province_code,
                "province_name": province_name,
                "city_code": city_code,
                "city_name": city_name,
                "search_keyword": search_keyword,
            },
        )

    def parse_list(self, response):
        meta = response.meta
        try:
            payload = json.loads(response.text)
        except json.JSONDecodeError:
            self.logger.warning("列表接口返回非 JSON：%s", response.text[:200])
            return

        code = payload.get("code")
        if code != 200:
            self.logger.warning(
                "列表接口异常：source=%s stage=%s page=%s code=%s message=%s",
                meta.get("source_name"),
                meta.get("stage"),
                meta.get("page_number"),
                code,
                payload.get("message"),
            )
            return

        data = payload.get("data") or {}
        current_page = int(data.get("current") or meta["page_number"])
        total_pages = int(data.get("pages") or current_page)

        if (
            self.max_pages is None
            and current_page == 1
            and total_pages > self.page_limit
            and self._can_split_range(meta["time_begin"], meta["time_end"])
        ):
            left_range, right_range = self._split_range(meta["time_begin"], meta["time_end"])
            self.logger.info(
                "查询结果超过 %s 页，自动拆分日期：source=%s stage=%s %s~%s -> %s~%s / %s~%s",
                self.page_limit,
                meta.get("source_name"),
                meta.get("stage"),
                meta["time_begin"],
                meta["time_end"],
                left_range[0],
                left_range[1],
                right_range[0],
                right_range[1],
            )
            for time_begin, time_end in (left_range, right_range):
                yield self._build_list_request(
                    meta["source_type"],
                    meta["source_name"],
                    meta["stage"],
                    meta["default_kind"],
                    1,
                    time_begin,
                    time_end,
                    meta.get("province_code"),
                    meta.get("province_name"),
                    meta.get("city_code"),
                    meta.get("city_name"),
                    meta.get("search_keyword"),
                )
            return

        if (
            self.max_pages is None
            and current_page == 1
            and total_pages > self.page_limit
            and not self._can_split_range(meta["time_begin"], meta["time_end"])
            and not meta.get("province_code")
        ):
            self.logger.info(
                "单日结果超过 %s 页，自动按省份拆分：source=%s stage=%s date=%s",
                self.page_limit,
                meta.get("source_name"),
                meta.get("stage"),
                meta.get("time_begin"),
            )
            for province_code, province_name in self.provinces.items():
                yield self._build_list_request(
                    meta["source_type"],
                    meta["source_name"],
                    meta["stage"],
                    meta["default_kind"],
                    1,
                    meta["time_begin"],
                    meta["time_end"],
                    province_code,
                    province_name,
                    search_keyword=meta.get("search_keyword"),
                )
            return

        if (
            self.max_pages is None
            and current_page == 1
            and total_pages > self.page_limit
            and not self._can_split_range(meta["time_begin"], meta["time_end"])
            and meta.get("province_code")
            and not meta.get("city_code")
        ):
            cities = self.city_map.get(meta["province_code"]) or []
            if cities:
                self.logger.info(
                    "按省份拆分后仍超过 %s 页，自动按城市拆分：source=%s stage=%s date=%s province=%s",
                    self.page_limit,
                    meta.get("source_name"),
                    meta.get("stage"),
                    meta.get("time_begin"),
                    meta.get("province_name"),
                )
                for city in cities:
                    city_code = city.get("id")
                    city_name = city.get("name")
                    if not city_code:
                        continue
                    yield self._build_list_request(
                        meta["source_type"],
                        meta["source_name"],
                        meta["stage"],
                        meta["default_kind"],
                        1,
                        meta["time_begin"],
                        meta["time_end"],
                        meta.get("province_code"),
                        meta.get("province_name"),
                        city_code,
                        city_name,
                        meta.get("search_keyword"),
                    )
                return
            self.logger.warning(
                "按省份拆分后仍超过 %s 页，且没有城市编码可继续拆分，只抓取前 %s 页：source=%s stage=%s date=%s province=%s",
                self.page_limit,
                self.page_limit,
                meta.get("source_name"),
                meta.get("stage"),
                meta.get("time_begin"),
                meta.get("province_name"),
            )

        if (
            self.max_pages is None
            and current_page == 1
            and total_pages > self.page_limit
            and not self._can_split_range(meta["time_begin"], meta["time_end"])
            and meta.get("province_code")
            and meta.get("city_code")
        ):
            self.logger.warning(
                "按城市拆分后仍超过 %s 页，只抓取前 %s 页：source=%s stage=%s date=%s province=%s city=%s",
                self.page_limit,
                self.page_limit,
                meta.get("source_name"),
                meta.get("stage"),
                meta.get("time_begin"),
                meta.get("province_name"),
                meta.get("city_name"),
            )

        records = data.get("records") or []
        for record in records:
            kind = self._classify_kind(record, meta["default_kind"], meta["stage"])
            if kind not in ("招标", "中标", "意向公告"):
                continue

            detail_url = self._detail_url(record.get("url"))
            if not detail_url:
                row = self._make_row(record, meta, None, None, None)
                self._write_row(kind, row)
                yield self._row_to_item(kind, row)
                continue
            if detail_url in self.seen_detail_urls:
                continue
            self.seen_detail_urls.add(detail_url)

            yield scrapy.Request(
                url=detail_url,
                callback=self.parse_detail,
                dont_filter=True,
                meta={
                    "record": record,
                    "list_meta": meta,
                    "kind": kind,
                    "detail_url": detail_url,
                },
            )

        next_page = current_page + 1
        effective_total_pages = min(total_pages, self.max_pages or self.page_limit)
        if next_page <= effective_total_pages:
            yield self._build_list_request(
                meta["source_type"],
                meta["source_name"],
                meta["stage"],
                meta["default_kind"],
                next_page,
                meta["time_begin"],
                meta["time_end"],
                meta.get("province_code"),
                meta.get("province_name"),
                meta.get("city_code"),
                meta.get("city_name"),
                meta.get("search_keyword"),
            )

    def _can_split_range(self, time_begin, time_end):
        begin = self._parse_date(time_begin)
        end = self._parse_date(time_end)
        return bool(begin and end and (end - begin).days > 1)

    def _split_range(self, time_begin, time_end):
        begin = self._parse_date(time_begin)
        end = self._parse_date(time_end)
        middle = begin + (end - begin) / 2
        middle = middle.date() if isinstance(middle, datetime) else middle
        middle_text = middle.isoformat()
        return (time_begin, middle_text), (middle_text, time_end)

    def _parse_date(self, value):
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return None

    def parse_detail(self, response):
        record = response.meta["record"]
        meta = response.meta["list_meta"]
        kind = response.meta["kind"]
        detail_url = response.meta["detail_url"]

        content_type = response.headers.get("Content-Type", b"").decode("utf-8", errors="ignore").lower()
        is_pdf = detail_url.lower().endswith(".pdf") or "application/pdf" in content_type
        if is_pdf:
            row = self._make_row(record, meta, response, "", detail_url, detail_fields={})
            self._write_row(kind, row)
            return self._row_to_item(kind, row)

        body_text = self._extract_text(response)
        detail_fields = self._extract_detail_fields(response, body_text)
        original_url = self._extract_original_url(response)
        file_links = self._extract_file_links(response)
        pdf_links = [link for link in file_links if ".pdf" in link.lower()]
        if ".pdf" in detail_url.lower():
            pdf_links.insert(0, detail_url)

        row = self._make_row(
            record=record,
            meta=meta,
            response=response,
            body_text=body_text,
            pdf_url="; ".join(dict.fromkeys(pdf_links)) if pdf_links else None,
            original_url=original_url,
            attachment_urls="; ".join(file_links) if file_links else None,
            detail_fields=detail_fields,
        )
        self._write_row(kind, row)
        return self._row_to_item(kind, row)

    def _detail_url(self, url):
        if not url:
            return None
        full_url = urljoin(self.list_page, url)
        return full_url.replace("/html/a/", "/html/b/")

    def _classify_kind(self, record, default_kind, stage):
        text = " ".join(
            self._clean_text(record.get(key))
            for key in ("title", "informationTypeText", "businessTypeText")
            if record.get(key)
        )
        if any(keyword in text for keyword in self.intent_keywords):
            return "意向公告"
        if any(keyword in text for keyword in self.win_keywords):
            return "中标"
        if any(keyword in text for keyword in self.bid_keywords):
            return "招标"
        if stage in {"0104", "0202", "0203", "0302", "0402", "0502", "2102", "2202", "2502", "9002"}:
            return "中标"
        return default_kind

    def _make_row(
        self,
        record,
        meta,
        response,
        body_text,
        pdf_url,
        original_url=None,
        attachment_urls=None,
        detail_fields=None,
    ):
        body_text = body_text or ""
        detail_fields = detail_fields or {}
        title_text = self._clean_text(record.get("title"))
        search_text = self._clean_text(f"{title_text} {body_text}")
        publish_time = self._first_not_empty(record.get("publishTime"), self._extract_publish_time(response))
        detail_url = response.url if response is not None else self._detail_url(record.get("url"))

        project_code = self._first_not_empty(
            record.get("tenderProjectCode"),
            self._extract_by_keywords(search_text, self.project_code_keywords, detail_fields),
        )

        row = {
            "标题": record.get("title"),
            "搜索关键词": meta.get("search_keyword"),
            "招标日期": publish_time,
            "金额信息": self._extract_money(search_text, detail_fields),
            "招标单位或招标人": self._extract_by_keywords(search_text, self.buyer_keywords, detail_fields),
            "中标单位或供应商": self._extract_by_keywords(search_text, self.supplier_keywords, detail_fields),
            "代理机构": self._extract_by_keywords(search_text, self.agency_keywords, detail_fields),
            "项目编号": project_code,
            "数据来源": self._first_not_empty(record.get("dataSourcesText"), meta.get("source_name")),
            "业务类型": record.get("businessTypeText"),
            "信息类型": record.get("informationTypeText"),
            "行业类型": record.get("industryTypeText"),
            "省份": self._first_not_empty(record.get("provinceText"), meta.get("province_name")),
            "城市": self._first_not_empty(record.get("cityText"), meta.get("city_name")),
            "交易平台": self._first_not_empty(record.get("transactionSourcesPlatformText"), self._extract_platform(response)),
            "详情页链接": detail_url,
            "原文链接": original_url,
            "PDF文件链接": pdf_url,
            "附件链接": attachment_urls,
            "正文摘要": self._summary(body_text),
            "抓取时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        return [self._value(row.get(header)) for header in self.headers]

    def _write_row(self, kind, row):
        writer = self.csv_writers.get(kind) or self.csv_writers["招标"]
        item = dict(zip(self.headers, row))
        writer.writerow(item)
        for file_obj in self.csv_files:
            file_obj.flush()

        if kind == "中标":
            self.win_count += 1
        elif kind == "意向公告":
            self.intent_count += 1
        else:
            self.bid_count += 1

    def _row_to_item(self, kind, row):
        item = dict(zip(self.headers, row))
        item["分类"] = kind
        return item

    def _extract_detail_fields(self, response, body_text):
        fields = {}
        self._merge_detail_fields(fields, self._extract_table_fields(response))
        self._merge_detail_fields(fields, self._extract_line_fields(response))
        self._merge_detail_fields(fields, self._extract_section_fields(body_text))
        return fields

    def _extract_table_fields(self, response):
        fields = {}
        rows = []
        for row in response.css("#mycontent tr"):
            cells = [
                self._clean_text(cell.xpath("string(.)").get())
                for cell in row.css("th,td")
            ]
            cells = [cell for cell in cells if cell]
            if len(cells) >= 2:
                rows.append(cells)

        for cells in rows:
            if len(cells) == 2:
                self._add_detail_field(fields, cells[0], cells[1])
                continue
            for index in range(0, len(cells) - 1, 2):
                self._add_detail_field(fields, cells[index], cells[index + 1])

        for index in range(len(rows) - 1):
            labels = rows[index]
            values = rows[index + 1]
            if len(labels) != len(values):
                continue
            if not any(self._canonical_label(label) for label in labels):
                continue
            for label, value in zip(labels, values):
                self._add_detail_field(fields, label, value)
        return fields

    def _extract_line_fields(self, response):
        fields = {}
        selectors = response.css("#mycontent p, #mycontent li, #mycontent div, #mycontent td")
        known_keywords = (
            self.project_code_keywords
            + self.buyer_keywords
            + self.supplier_keywords
            + self.agency_keywords
            + self.money_keywords
        )
        for selector in selectors:
            line = self._clean_text(selector.xpath("string(.)").get())
            if not line or "：" not in line and ":" not in line:
                continue
            for keyword in sorted(set(known_keywords), key=len, reverse=True):
                value = self._extract_after_label(line, keyword)
                if value:
                    self._add_detail_field(fields, keyword, value)
        return fields

    def _extract_section_fields(self, text):
        fields = {}
        section_rules = (
            ("招标单位或招标人", ("采购人信息", "招标人信息", "采购单位信息", "招标单位信息", "建设单位信息", "项目单位信息")),
            ("代理机构", ("采购代理机构信息", "招标代理机构信息", "代理机构信息", "招标代理信息")),
            ("中标单位或供应商", ("中标供应商信息", "成交供应商信息", "中标人信息", "成交人信息", "供应商信息")),
        )
        value_labels = ("名称", "名 称", "单位名称", "供应商名称")
        for canonical, section_keywords in section_rules:
            for section_keyword in section_keywords:
                for match in re.finditer(self._label_pattern(section_keyword), text):
                    snippet = text[match.end(): match.end() + 500]
                    for value_label in value_labels:
                        value = self._extract_after_label(snippet, value_label)
                        if value:
                            self._add_canonical_field(fields, canonical, value)
                            break
                    if fields.get(canonical):
                        break
                if fields.get(canonical):
                    break
        return fields

    def _merge_detail_fields(self, target, source):
        for label, value in source.items():
            self._add_canonical_field(target, label, value)

    def _add_detail_field(self, fields, label, value):
        canonical = self._canonical_label(label)
        if not canonical:
            return
        self._add_canonical_field(fields, canonical, value)

    def _add_canonical_field(self, fields, canonical, value):
        value = self._clean_field(value)
        if not value:
            return
        existing = fields.get(canonical)
        if not existing:
            fields[canonical] = value
            return
        values = [part.strip() for part in existing.split(";") if part.strip()]
        for index, old_value in enumerate(values):
            if value == old_value:
                return
            if value in old_value:
                values[index] = value
                fields[canonical] = "; ".join(values[:5])
                return
            if old_value in value:
                return
        if value not in values:
            values.append(value)
            fields[canonical] = "; ".join(values[:5])

    def _canonical_label(self, label):
        label = self._normalize_label(label)
        if not label:
            return None
        if any(noisy in label for noisy in ("资格", "要求", "方式", "时间", "地点", "地址", "电话", "联系人")):
            return None
        groups = (
            ("项目编号", self.project_code_keywords),
            ("招标单位或招标人", self.buyer_keywords),
            ("中标单位或供应商", self.supplier_keywords),
            ("代理机构", self.agency_keywords),
            ("金额信息", self.money_keywords),
        )
        for canonical, keywords in groups:
            for keyword in keywords:
                normalized_keyword = self._normalize_label(keyword)
                if not normalized_keyword:
                    continue
                if label == normalized_keyword or label.endswith(normalized_keyword) or normalized_keyword in label:
                    return canonical
        return None

    def _normalize_label(self, value):
        value = self._clean_text(value)
        value = re.sub(r"[\s　：:（）()【】\[\]<>《》]", "", value)
        return value.strip()

    def _label_pattern(self, label):
        return r"\s*".join(re.escape(char) for char in label)

    def _extract_after_label(self, text, label):
        if not text:
            return None
        pattern = rf"{self._label_pattern(label)}\s*[：:]\s*(.+)"
        match = re.search(pattern, text)
        if not match:
            return None
        return self._clean_field(match.group(1))

    def _lookup_detail_fields(self, detail_fields, keywords):
        if not detail_fields:
            return []
        canonical_keys = []
        for keyword in keywords:
            canonical = self._canonical_label(keyword)
            if canonical and canonical not in canonical_keys:
                canonical_keys.append(canonical)
        results = []
        for canonical in canonical_keys:
            value = detail_fields.get(canonical)
            if not value:
                continue
            for part in value.split(";"):
                part = self._clean_field(part)
                if part and part not in results:
                    results.append(part)
        return results

    def _extract_text(self, response):
        content = response.css("#mycontent").xpath("string(.)").get()
        if not content:
            content = response.css("body").xpath("string(.)").get()
        return self._clean_text(content)

    def _extract_publish_time(self, response):
        if response is None:
            return None
        text = self._clean_text(response.css(".p_o").xpath("string(.)").get())
        match = re.search(r"发布时间[:：]\s*([0-9]{4}-[0-9]{2}-[0-9]{2}(?:\s+[0-9]{2}:[0-9]{2})?)", text)
        return match.group(1) if match else None

    def _extract_platform(self, response):
        if response is None:
            return None
        return self._clean_text(response.css("#platformName::text").get())

    def _extract_original_url(self, response):
        href = response.css(".detail_url a::attr(href)").get()
        if not href:
            return None
        href = href.strip()
        if href in {"无", "#", "javascript:;"}:
            return None
        return response.urljoin(href)

    def _extract_file_links(self, response):
        links = []
        for href in response.css("a::attr(href)").getall():
            href = (href or "").strip()
            if not href or href in {"无", "#", "javascript:;"} or href.lower().startswith("javascript:"):
                continue
            full_url = response.urljoin(href)
            lower_url = full_url.lower()
            if any(ext in lower_url for ext in (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".zip", ".rar")):
                links.append(full_url)
        return list(dict.fromkeys(links))

    def _extract_by_keywords(self, text, keywords, detail_fields=None):
        if not text:
            return None
        results = []
        for value in self._lookup_detail_fields(detail_fields, keywords):
            if value and value not in results:
                results.append(value)
            if len(results) >= 3:
                return "; ".join(results)
        for keyword in keywords:
            pattern = rf"{self._label_pattern(keyword)}\s*[：:]\s*(.{{2,180}}?)(?=\s*(?:{self._stop_label_pattern()})\s*[：:]|[。；;\n\r]|$)"
            for match in re.finditer(pattern, text):
                value = self._clean_field(match.group(1))
                if value and value not in results:
                    results.append(value)
                if len(results) >= 3:
                    return "; ".join(results)
        return "; ".join(results) if results else None

    def _extract_money(self, text, detail_fields=None):
        if not text:
            return None

        results = []
        for value in self._lookup_detail_fields(detail_fields, self.money_keywords):
            value = self._clean_money_value(value)
            if value and value not in results:
                results.append(value)
            if len(results) >= 5:
                return "; ".join(results)

        for keyword in self.money_keywords:
            pattern = rf"{self._label_pattern(keyword)}\s*[：:]\s*(.{{1,160}}?(?:元|万元|亿元|万|亿))"
            for match in re.finditer(pattern, text):
                value = self._clean_money_value(match.group(1))
                if value and value not in results:
                    results.append(f"{keyword}: {value}")
                if len(results) >= 5:
                    return "; ".join(results)

        for match in re.finditer(r"(?:￥|¥|人民币)?\s*[0-9][0-9,，]*(?:\.[0-9]+)?\s*(?:元|万元|亿元)", text):
            value = self._clean_money_value(match.group(0))
            if value and value not in results:
                results.append(value)
            if len(results) >= 5:
                break
        return "; ".join(results) if results else None

    def _stop_label_pattern(self):
        labels = (
            "地址",
            "联系人",
            "联系电话",
            "电话",
            "联系方式",
            "邮箱",
            "电子邮件",
            "传真",
            "开户银行",
            "账号",
            "采购人",
            "招标人",
            "代理机构",
            "采购代理机构",
            "招标代理机构",
            "中标人",
            "成交供应商",
            "供应商名称",
            "项目编号",
            "项目名称",
            "预算金额",
            "最高限价",
            "中标金额",
            "成交金额",
            "开标时间",
            "公示开始时间",
        )
        return "|".join(self._label_pattern(label) for label in labels)

    def _clean_money_value(self, value):
        value = self._clean_field(value)
        if not value:
            return None
        value = re.sub(r"\s+", "", value)
        match = re.search(r"(?:￥|¥|人民币)?[0-9][0-9,，]*(?:\.[0-9]+)?(?:元|万元|亿元|万|亿)", value)
        if match:
            return match.group(0)
        if any(unit in value for unit in ("元", "万元", "亿元", "万", "亿")):
            return value[:80]
        return None

    def _summary(self, text, length=220):
        text = self._clean_text(text)
        if not text:
            return None
        return text[:length]

    def _first_not_empty(self, *values):
        for value in values:
            if self._value(value) != self.null_value:
                return value
        return None

    def _clean_field(self, value):
        value = self._clean_text(value)
        if not value:
            return None
        value = re.split(
            r"(?:采购人信息|招标人信息|采购代理机构信息|招标代理机构信息|代理机构信息|项目联系方式|"
            r"联系地址|地址|联系人|联系电话|电话|联系方式|邮箱|电子邮件|传真|"
            r"开户银行|账号|统一社会信用代码|采购代理机构|招标代理机构|代理机构|招标代理|招标机构|招标人|采购人|供应商|监督部门|"
            r"招标项目名称|采购项目名称|项目名称|项目实施地点|招标产品列表|投标人资格|预算金额|最高限价|"
            r"招标范围|开标时间|公示开始时间|评标公示截止时间|中标候选人名单|候选人名单|评审专家|主要标的信息|"
            r"服务范围|服务要求|服务时间|服务标准|品牌|规格型号|数量|单价|"
            r"原公告|首次公告|更正事项|公告期限|其他补充事宜|凡对本次公告内容提出询问)[：:]|"
            r"名称[：:]|原公告|首次公告|项目名称|转让标的所在地区|[一二三四五六七八九十]+、|[0-9]+\.",
            value,
        )[0]
        value = value.strip(" ：:，,；;。|")
        value = re.sub(r"^(信息)?\s*(名称|单位名称)\s*[：:]", "", value).strip()
        if value in {"无", "暂无", "详见公告", "详见附件"}:
            return None
        if value in {"转让标的所在地区", "项目名称", "原公告"}:
            return None
        return value or None

    def _clean_text(self, value):
        if value is None:
            return ""
        value = re.sub(r"\s+", " ", str(value))
        value = re.sub(r"名\s*称", "名称", value)
        value = re.sub(r"地\s*址", "地址", value)
        value = re.sub(r"联\s*系\s*方\s*式", "联系方式", value)
        value = re.sub(r"联\s*系\s*人", "联系人", value)
        value = re.sub(r"电\s*话", "电话", value)
        return value.strip()

    def _value(self, value):
        value = self._clean_text(value)
        return value if value else self.null_value

    def closed(self, reason):
        for file_obj in self.csv_files:
            file_obj.flush()
            file_obj.close()
        self.logger.info("已保存：%s，记录数：%s", self.csv_paths.get("招标信息"), self.bid_count)
        self.logger.info("已保存：%s，记录数：%s", self.csv_paths.get("中标信息"), self.win_count)
        self.logger.info("已保存：%s，记录数：%s", self.csv_paths.get("意向公告信息"), self.intent_count)
