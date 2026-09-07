# -*- coding: utf-8 -*-
"""红果短剧榜（drama）数据域：快照读取归一 + 标准库采集器。

方寸红果能力并入 fanqie-radar（2026-09-07）。与番茄（schema 域，categories/books）
结构不同：红果快照是 boards/series_id 结构，独立成域，避免污染番茄读取。

快照文件契约：
  fanqie_drama_ranks_{YYYYMMDD}.json
    {"date":"2026-09-05","boards":{
       "hot-drama":{"label":"红果热播榜","items":[
          {"rank":1,"name":"…","series_id":"767780…","heat":"7975万热","raw_heat":79750000},
          ...]},
       ...}}

榜单（每榜 20 条）：
  hot-drama         红果热播榜（总榜）
  hot-ai-drama      AI 短剧榜
  hot-comic-drama   漫画短剧榜
  hot-real-drama    真人短剧榜

CLI：
  python -m fanqie_index.drama                    # 展示最新四榜 TOP
  python -m fanqie_index.drama --board hot-drama  # 只看单榜
  python -m fanqie_index.drama --scrape           # 抓今天四榜（落盘 fanqie_drama_ranks_*.json）
  python -m fanqie_index.drama --scrape --date 2026-09-05
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import urllib.request
import urllib.error
from datetime import date as _date
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PREFIX = "fanqie_drama_ranks_"
SUFFIX = ".json"
BOARDS = {
    "hot-drama": "红果热播榜",
    "hot-ai-drama": "AI短剧榜",
    "hot-comic-drama": "漫画短剧榜",
    "hot-real-drama": "真人短剧榜",
}
_BASE = "https://hongguoduanju.com/rank/"
_OUTC = Path.cwd() / "data"

_UA_LIST = [
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

_ITEM_BLOCK = re.compile(r'<li class="pc-list-item[\s\S]*?</li>')
_SID = re.compile(r"/detail\?series_id=(\d+)")
_RANK = re.compile(r'pc-badge-number-[\w]+">(\d+)</span>')
_NAME = re.compile(r"<h2[^>]*>([^<]+)</h2>")
_HEAT = re.compile(r"([\d.]+万?热)")


def _data_dirs() -> list[Path]:
    """红果快照目录（独立探测，不依赖番茄 schema 目录判定）。

    优先级：$FANQIE_INDEX_DRAMA_DATA_DIR →
            $FANQIE_INDEX_DATA_DIRS（与番茄共享）→ ./data。
    无内置示例数据：红果为新域，缺数据时 available=False，提示先 --scrape。
    """
    for env in ("FANQIE_INDEX_DRAMA_DATA_DIR", "FANQIE_INDEX_DATA_DIRS"):
        v = os.environ.get(env)
        if v:
            return [Path(p) for p in v.split(os.pathsep) if p.strip()]
    single = os.environ.get("FANQIE_INDEX_DATA_DIR") or ""
    dirs = [Path(p) for p in (single,) if p]
    dirs.append(_OUTC)
    has = [d for d in dirs if d.is_dir() and any(d.glob(f"{PREFIX}*{SUFFIX}"))]
    return has or [d for d in dirs if d.is_dir()]


def snapshot_files(dirs: list[Path] | None = None) -> list[Path]:
    """全部红果快照（按文件名排序=日期序）。"""
    seen: set[str] = set()
    out: list[Path] = []
    for d in (dirs or _data_dirs()):
        if not d.is_dir():
            continue
        for f in sorted(d.glob(f"{PREFIX}*{SUFFIX}")):
            if f.name in seen:
                continue
            seen.add(f.name)
            out.append(f)
    return sorted(out, key=lambda p: p.name)


def normalize_item(item: dict, board: str, label: str, date: str, src: str) -> dict:
    """归一化单条短剧（series_id 必有，全量可寻址）。"""
    return {
        "name": (item.get("name") or "").strip(),
        "series_id": str(item.get("series_id") or "").strip(),
        "rank": int(item.get("rank") or 0),
        "heat": (item.get("heat") or "").strip(),
        "raw_heat": int(item.get("raw_heat") or 0),
        "board": board,
        "board_label": label,
        "date": date,
        "source_file": src,
    }


def load_snapshot(f: Path) -> dict:
    """读单个红果快照 → 归一化 flat 条目（带 board/date 注入）。"""
    raw = json.loads(f.read_text(encoding="utf-8"))
    date = str(raw.get("date") or f.stem.replace(PREFIX, ""))
    rows: list[dict] = []
    for board, meta in (raw.get("boards") or {}).items():
        label = str(meta.get("label") or BOARDS.get(board, board))
        for it in (meta.get("items") or []):
            rows.append(normalize_item(it, board, label, date, f.name))
    return {"date": date, "file": f.name, "rows": rows}


def latest(board: str = "", dirs: list[Path] | None = None) -> dict | None:
    """最新一份红果快照（可仅取某榜单归一化数据），无则 None。"""
    files = snapshot_files(dirs)
    if not files:
        return None
    snap = load_snapshot(files[-1])
    if board:
        snap["rows"] = [r for r in snap["rows"] if r["board"] == board]
    return snap


def all_books(board: str = "", top: int | None = None,
              dirs: list[Path] | None = None) -> list[dict]:
    """最新快照的全部短剧条目（board 过滤，top 截断）。"""
    s = latest(board, dirs)
    rows = list(s["rows"]) if s else []
    if top:
        rows = rows[:int(top)]
    return rows


def find(query: str, dirs: list[Path] | None = None, limit: int = 20) -> list[dict]:
    """跨全部红果快照按剧名模糊查找（去重取最新，series_id 必有）。"""
    q = (query or "").strip()
    if not q:
        return []
    best: dict[str, dict] = {}
    for f in snapshot_files(dirs):
        snap = load_snapshot(f)
        for r in snap["rows"]:
            if q in r["name"] and r["series_id"]:
                old = best.get(r["series_id"])
                if old is None or r["date"] >= old["date"]:
                    best[r["series_id"]] = r
    rows = sorted(best.values(), key=lambda r: (-int(r["date"] or 0), -r["raw_heat"]))
    return rows[:max(1, min(int(limit), 100))]


def stats(dirs: list[Path] | None = None) -> dict:
    """数据概览：快照数 / 条目数（按 series_id 去重）/ 各榜单条数。"""
    files = snapshot_files(dirs)
    ids: set[str] = set()
    per_board: dict[str, int] = {}
    rows = 0
    for f in files:
        snap = load_snapshot(f)
        rows += len(snap["rows"])
        for r in snap["rows"]:
            if r["series_id"]:
                ids.add(r["series_id"])
            per_board[r["board"]] = per_board.get(r["board"], 0) + 1
    s = latest(dirs=dirs)
    return {"snapshots": len(files), "titles": len(ids), "titles_rows": rows,
            "boards": per_board,
            "latest": s["date"] if s else None,
            "dirs": [str(d) for d in _data_dirs() if d.is_dir()]}


# ── 采集器（标准库 urllib，零第三方依赖；改写自方寸 scrape_hongguo_drama_ranks.py）──

def _http_get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": random.choice(_UA_LIST)})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def parse_heat(text: str) -> tuple[str, int]:
    """'7975万热' → ('7975万热', 79750000)；无热度返回 ('', 0)。"""
    if not text:
        return "", 0
    m = re.search(r"([\d.]+)(万?)热", text)
    if not m:
        return text, 0
    val = float(m.group(1))
    if m.group(2):
        val *= 10000
    return text, int(val)


def fetch_board(board: str) -> list[dict]:
    """抓单个榜单（网页 SSR）。"""
    html = _http_get(_BASE + board)
    items: list[dict] = []
    for block in _ITEM_BLOCK.findall(html):
        sid = _SID.search(block)
        rank = _RANK.search(block)
        name = _NAME.search(block)
        heat = _HEAT.search(block)
        if not (sid and name):
            continue
        heat_text, raw = parse_heat(heat.group(1) if heat else "")
        items.append({
            "rank": int(rank.group(1)) if rank else 0,
            "name": name.group(1).strip(),
            "series_id": sid.group(1),
            "heat": heat_text,
            "raw_heat": raw,
        })
    return items


def scrape(date: str = "", boards: list[str] | None = None,
           out_dir: Path | None = None) -> Path | None:
    """抓指定榜（默认四榜）落盘 fanqie_drama_ranks_{date}.json，返回落盘路径。"""
    d = date or _date.today().isoformat()
    target = boards or list(BOARDS)
    snapshot = {"date": d, "boards": {}}
    for b in target:
        items = fetch_board(b)
        snapshot["boards"][b] = {"label": BOARDS[b], "items": items}
        err = ""
        if not items:
            err = "（空，可能结构变更或网络异常）"
        top = items[0]["name"] if items else "?"
        print(f"{BOARDS[b]}：{len(items)} 条 | TOP1《{top}》{items[0]['heat'] if items else ''}{err}")
    (out_dir or _OUTC).mkdir(parents=True, exist_ok=True)
    safe = d.replace("-", "")
    out = (out_dir or _OUTC) / f"{PREFIX}{safe}{SUFFIX}"
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n✅ 已落盘：{out}（{out.stat().st_size / 1024:.0f} KB）")
    return out


def main():
    ap = argparse.ArgumentParser(description="红果短剧榜（fanqie-radar drama 域）")
    ap.add_argument("--board", default="", help="只看单榜：hot-drama/hot-ai-drama/hot-comic-drama/hot-real-drama")
    ap.add_argument("--scrape", action="store_true", help="抓取榜单并落盘")
    ap.add_argument("--date", default=None, help="快照日期 YYYY-MM-DD（默认今天）")
    ap.add_argument("--top", type=int, default=0, help="每榜显示条数（0=全部）")
    args = ap.parse_args()

    if args.scrape:
        scrape(date=args.date, boards=[args.board] if args.board else None)
        return

    print(f"📺 红果短剧榜（fanqie-radar）\n")
    s = latest(args.board)
    if not s:
        print("❌ 未找到红果快照。先采集：python -m fanqie_index.drama --scrape")
        return
    print(f"（快照 {s['file']} • 共 {len(s['rows'])} 条）\n")
    top = args.top or 0
    cur_board = None
    for r in s["rows"]:
        if r["board"] != cur_board:
            cur_board = r["board"]
            print(f"\n■ {r['board_label']}")
        if top and r["rank"] > top:
            continue
        print(f"  {r['rank']:>2}. {r['name']}（{r['heat']}）{r['series_id']}")


if __name__ == "__main__":
    main()