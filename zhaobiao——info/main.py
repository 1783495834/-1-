import csv
import json
import os
import re
import subprocess
import sys
import threading
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field


BASE_DIR = Path(__file__).resolve().parent
SPIDER_FILE = BASE_DIR / "zhaobiao.py"
RUNS_DIR = BASE_DIR / "data" / "runs"
STATIC_DIR = BASE_DIR / "static"

CATEGORY_FILES = {
    "bid": "招标信息.csv",
    "win": "中标信息.csv",
    "intent": "意向公告信息.csv",
}

CATEGORY_LABELS = {
    "bid": "招标信息",
    "win": "中标信息",
    "intent": "意向公告信息",
}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RUN_ID_RE = re.compile(r"^[0-9a-f]{32}$")
status_lock = threading.Lock()

app = FastAPI(title="招投标关键词采集服务")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class CrawlRequest(BaseModel):
    start_date: str | None = Field(default=None, description="开始日期，格式 YYYY-MM-DD")
    end_date: str | None = Field(default=None, description="结束日期，格式 YYYY-MM-DD")
    keywords: str = Field(default="数字化 档案、库房", description="关键词，支持空格、逗号、顿号分隔")
    max_pages: int | None = Field(default=None, ge=1, le=500, description="测试用，每个查询最多抓几页")
    polite: bool = Field(default=True, description="是否使用更温和的抓取速度")


def default_dates() -> tuple[str, str]:
    today = date.today()
    return (today - timedelta(days=10)).isoformat(), (today + timedelta(days=1)).isoformat()


def validate_date(value: str, field_name: str) -> None:
    if not DATE_RE.match(value):
        raise HTTPException(status_code=400, detail=f"{field_name} 必须是 YYYY-MM-DD 格式")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"{field_name} 不是有效日期") from exc


def run_dir(run_id: str) -> Path:
    if not RUN_ID_RE.match(run_id):
        raise HTTPException(status_code=404, detail="任务不存在")
    path = (RUNS_DIR / run_id).resolve()
    if not str(path).startswith(str(RUNS_DIR.resolve())):
        raise HTTPException(status_code=404, detail="任务不存在")
    return path


def status_path(run_id: str) -> Path:
    return run_dir(run_id) / "status.json"


def write_status(run_id: str, data: dict[str, Any]) -> None:
    path = status_path(run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with status_lock:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_status(run_id: str) -> dict[str, Any]:
    path = status_path(run_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="任务不存在")
    return json.loads(path.read_text(encoding="utf-8"))


def tail_text(value: str, limit: int = 8000) -> str:
    return value[-limit:] if value else ""


def build_command(payload: CrawlRequest, output_dir: Path) -> list[str]:
    start_date, end_date = payload.start_date, payload.end_date
    command = [
        sys.executable,
        "-m",
        "scrapy",
        "runspider",
        str(SPIDER_FILE),
        "-a",
        f"start_date={start_date}",
        "-a",
        f"end_date={end_date}",
        "-a",
        f"search_keywords={payload.keywords}",
        "-a",
        f"output_dir={output_dir}",
    ]
    if payload.max_pages:
        command.extend(["-a", f"max_pages={payload.max_pages}"])
    if payload.polite:
        command.extend(
            [
                "-s",
                "CONCURRENT_REQUESTS=2",
                "-s",
                "DOWNLOAD_DELAY=2",
                "-s",
                "RANDOMIZE_DOWNLOAD_DELAY=True",
                "-s",
                "AUTOTHROTTLE_ENABLED=True",
                "-s",
                "AUTOTHROTTLE_START_DELAY=2",
                "-s",
                "AUTOTHROTTLE_MAX_DELAY=15",
                "-s",
                "AUTOTHROTTLE_TARGET_CONCURRENCY=1.0",
            ]
        )
    return command


def run_spider_task(run_id: str, payload: CrawlRequest) -> None:
    output_dir = run_dir(run_id)
    command = build_command(payload, output_dir)
    started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    write_status(
        run_id,
        {
            "run_id": run_id,
            "status": "running",
            "started_at": started_at,
            "finished_at": None,
            "keywords": payload.keywords,
            "start_date": payload.start_date,
            "end_date": payload.end_date,
            "command": command,
            "files": CATEGORY_FILES,
            "stdout_tail": "",
            "stderr_tail": "",
        },
    )
    try:
        result = subprocess.run(
            command,
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        status = "completed" if result.returncode == 0 else "failed"
        detail = read_status(run_id)
        detail.update(
            {
                "status": status,
                "returncode": result.returncode,
                "finished_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "stdout_tail": tail_text(result.stdout),
                "stderr_tail": tail_text(result.stderr),
                "counts": count_all_categories(output_dir),
            }
        )
        write_status(run_id, detail)
    except Exception as exc:
        detail = read_status(run_id)
        detail.update(
            {
                "status": "failed",
                "finished_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "error": repr(exc),
            }
        )
        write_status(run_id, detail)


def count_csv_rows(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8-sig", newline="") as file_obj:
        reader = csv.reader(file_obj)
        next(reader, None)
        return sum(1 for _ in reader)


def count_all_categories(output_dir: Path) -> dict[str, int]:
    return {key: count_csv_rows(output_dir / filename) for key, filename in CATEGORY_FILES.items()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/defaults")
def defaults() -> dict[str, Any]:
    start, end = default_dates()
    return {
        "start_date": start,
        "end_date": end,
        "keywords": "数字化 档案、库房",
        "categories": CATEGORY_LABELS,
    }


@app.post("/api/crawl")
def start_crawl(payload: CrawlRequest) -> dict[str, Any]:
    start, end = default_dates()
    payload.start_date = payload.start_date or start
    payload.end_date = payload.end_date or end
    validate_date(payload.start_date, "start_date")
    validate_date(payload.end_date, "end_date")
    if payload.start_date > payload.end_date:
        raise HTTPException(status_code=400, detail="start_date 不能晚于 end_date")
    if not payload.keywords.strip():
        raise HTTPException(status_code=400, detail="keywords 不能为空")

    run_id = uuid.uuid4().hex
    output_dir = run_dir(run_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    initial_status = {
        "run_id": run_id,
        "status": "queued",
        "started_at": None,
        "finished_at": None,
        "keywords": payload.keywords,
        "start_date": payload.start_date,
        "end_date": payload.end_date,
        "files": CATEGORY_FILES,
        "counts": {"bid": 0, "win": 0, "intent": 0},
    }
    write_status(run_id, initial_status)
    thread = threading.Thread(target=run_spider_task, args=(run_id, payload), daemon=True)
    thread.start()
    return {"run_id": run_id, "status": "queued"}


@app.get("/api/status/{run_id}")
def get_status(run_id: str) -> dict[str, Any]:
    detail = read_status(run_id)
    output_dir = run_dir(run_id)
    detail["counts"] = count_all_categories(output_dir)
    return detail


@app.get("/api/results/{run_id}")
def get_results(
    run_id: str,
    category: str = Query(default="bid", pattern="^(bid|win|intent)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> dict[str, Any]:
    output_dir = run_dir(run_id)
    csv_path = output_dir / CATEGORY_FILES[category]
    if not csv_path.exists():
        return {
            "run_id": run_id,
            "category": category,
            "label": CATEGORY_LABELS[category],
            "page": page,
            "page_size": page_size,
            "total": 0,
            "rows": [],
        }
    start_index = (page - 1) * page_size
    end_index = start_index + page_size
    rows = []
    total = 0
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file_obj:
        reader = csv.DictReader(file_obj)
        for index, row in enumerate(reader):
            total += 1
            if start_index <= index < end_index:
                rows.append(row)
    return {
        "run_id": run_id,
        "category": category,
        "label": CATEGORY_LABELS[category],
        "page": page,
        "page_size": page_size,
        "total": total,
        "rows": rows,
    }


@app.get("/api/download/{run_id}/{category}")
def download_csv(run_id: str, category: str) -> FileResponse:
    if category not in CATEGORY_FILES:
        raise HTTPException(status_code=404, detail="分类不存在")
    output_dir = run_dir(run_id)
    csv_path = output_dir / CATEGORY_FILES[category]
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="CSV 文件不存在")
    return FileResponse(csv_path, media_type="text/csv", filename=CATEGORY_FILES[category])
