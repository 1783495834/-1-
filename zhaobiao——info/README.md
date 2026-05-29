# 招投标关键词采集与展示

这个项目提供一个 FastAPI 后端和一个前端页面，用来按关键词采集全国公共资源交易平台的招投标信息，并把结果保存为本地 CSV 文件后展示到页面。

## 功能

- 默认关键词：`数字化`、`档案`、`库房`
- 默认时间范围：近十天
- 分类保存：`招标信息.csv`、`中标信息.csv`、`意向公告信息.csv`
- 支持前端日期筛选和关键词输入
- 支持结果分页展示和 CSV 下载

## 本地运行

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

`venv` 是 Python 虚拟环境，用来隔离项目依赖。  
`uvicorn` 是运行 FastAPI 的 ASGI 服务程序。`ASGI` 是 Python Web 应用和服务器之间的一种通信规范。

打开：

```text
http://127.0.0.1:8000
```

## API

启动采集：

```http
POST /api/crawl
```

请求体示例：

```json
{
  "start_date": "2026-05-19",
  "end_date": "2026-05-30",
  "keywords": "数字化 档案、库房",
  "polite": true
}
```

查询状态：

```http
GET /api/status/{run_id}
```

查询结果：

```http
GET /api/results/{run_id}?category=bid&page=1&page_size=20
```

`category` 可选值：

- `bid`：招标信息
- `win`：中标信息
- `intent`：意向公告信息

下载 CSV：

```http
GET /api/download/{run_id}/{category}
```

## 部署说明

生产环境建议使用：

- `systemd` 管理 FastAPI 后台服务
- `Nginx` 监听公网 80 端口，并反向代理到 `127.0.0.1:8000`

`Nginx` 是反向代理服务器，负责把公网 HTTP 请求转发给本机 FastAPI 服务。它本身不直接运行爬虫，爬虫由 FastAPI 后端通过 `subprocess` 调用 Scrapy 执行。
