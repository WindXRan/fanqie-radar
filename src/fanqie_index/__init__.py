# -*- coding: utf-8 -*-
"""fanqie-radar（番茄雷达）：番茄小说榜单数据 + 扫榜选书工作台 + MCP 服务。

定位：读取/分析内核纯读本地快照（不依赖外部服务、纯 Python 标准库、零第三方依赖）；
数据来源 = 内置标准库采集器（scraper，urllib 直抓公开榜单页 + 固定延迟 + UA 轮换）
或用户自备快照目录（FANQIE_INDEX_DATA_DIRS）。即「读取分析面零爬取，数据更新走内置
采集器」——不是『零爬虫』，包内含刷新全站 4 榜的内置采集器。

子模块：
  schema   榜单快照：目录探测 / 元数据解析 / 书目归一 / 查找 / 统计
  scoring  仿写选书六维评分（完结短书）+ 男频连载母本评分
  analysis 题材热度 / 跨榜强信号 / 书名热词 / 多日趋势差分
  scraper  内置扫榜采集器（标准库 urllib，刷新数据快照）
  mcp_server  stdio MCP 服务入口（python -m fanqie_index.mcp_server）

顶层 API 兼容面（2026-09-07 对齐方寸 tools/scan/fanqie_index.py 旧用法）：
  读取面（schema）全部提升到顶层——all_books/latest/find/stats/load_books/
  snapshot_files/snapshots/parse_reads/normalize_book/data_dirs 可直接
  `import fanqie_index as fi; fi.all_books(...)` 调用。
"""
from . import schema, scoring, analysis, mcp_server, drama

# 读取面提升到顶层（兼容方寸旧版 `fi.all_books(...)` 用法）
from .schema import (  # noqa: F401
    all_books, data_dirs, find, latest, load_books, normalize_book,
    parse_reads, snapshot_files, snapshots, stats, to_download,
)

__version__ = "0.3.0"

__all__ = ["schema", "scoring", "analysis", "mcp_server", "drama",
           "all_books", "data_dirs", "find", "latest", "load_books",
           "normalize_book", "parse_reads", "snapshot_files", "snapshots",
           "stats", "to_download"]
