# -*- coding: utf-8 -*-
"""红果短剧域（drama）测试：读取归一 / series_id 寻址 / 与番茄域隔离。"""
import json
from pathlib import Path

import fanqie_index.drama as DR
import fanqie_index.schema as S


def _snap(date: str = "20260907") -> dict:
    return {
        "date": date,
        "boards": {
            "hot-drama": {"label": "红果热播榜", "items": [
                {"rank": 1, "name": "糯糯下山", "series_id": "111",
                 "heat": "7975万热", "raw_heat": 79750000},
                {"rank": 2, "name": "三天后穿越", "series_id": "222",
                 "heat": "6087万热", "raw_heat": 60870000},
            ]},
            "hot-ai-drama": {"label": "AI短剧榜", "items": [
                {"rank": 1, "name": "AI神剧", "series_id": "333",
                 "heat": "1234万热", "raw_heat": 12340000},
            ]},
        },
    }


def _mk_snapshots(tmp_path: Path) -> list[Path]:
    d1 = tmp_path / "fanqie_drama_ranks_20260906.json"
    d1.write_text(json.dumps(_snap("20260906"), ensure_ascii=False), encoding="utf-8")
    d2 = tmp_path / "fanqie_drama_ranks_20260907.json"
    d2.write_text(json.dumps(_snap("20260907"), ensure_ascii=False), encoding="utf-8")
    return [tmp_path]


def test_drama_snapshot_normalize(tmp_path):
    dirs = _mk_snapshots(tmp_path)
    s = DR.latest("hot-drama", dirs=dirs)
    assert s is not None and s["date"] == "20260907"
    assert len(s["rows"]) == 2
    r = s["rows"][0]
    assert r["series_id"] == "111"
    assert r["name"] == "糯糯下山"
    assert r["raw_heat"] == 79750000
    assert r["board_label"] == "红果热播榜"


def test_drama_all_board_filter(tmp_path):
    dirs = _mk_snapshots(tmp_path)
    all_rows = DR.all_books(dirs=dirs)
    assert len(all_rows) == 3
    ai = DR.all_books("hot-ai-drama", dirs=dirs)
    assert len(ai) == 1 and ai[0]["series_id"] == "333"


def test_drama_find_dedup_latest(tmp_path):
    dirs = _mk_snapshots(tmp_path)
    rows = DR.find("糯糯", dirs=dirs)
    assert len(rows) == 1 and rows[0]["date"] == "20260907"  # 去重取最新
    assert DR.find("不存在的剧", dirs=dirs) == []


def test_drama_stats(tmp_path):
    dirs = _mk_snapshots(tmp_path)
    st = DR.stats(dirs=dirs)
    assert st["snapshots"] == 2
    assert st["titles"] == 3          # series_id 去重，两日重复只计一次
    assert st["latest"] == "20260907"


def test_drama_snapshot_not_polluting_schema(tmp_path):
    """红果 drama 快照不得被番茄域 glob 纳入（防止 stats 虚高 / 解析污染）。"""
    # 目录里只有红果快照 → 番茄域应判为无番茄快照（data_dirs 不命中）
    _mk_snapshots(tmp_path)
    assert S.snapshot_files(dirs=[tmp_path]) == []
    # 混放番茄 + 红果 → 番茄 glob 只应拿到番茄文件
    tom = tmp_path / "fanqie_female_read_ranks_20260907.json"
    tom.write_text(json.dumps({"date": "20260907", "books": [
        {"title": "书A", "url": "https://fanqienovel.com/page/999"}]}, ensure_ascii=False),
        encoding="utf-8")
    names = {p.name for p in S.snapshot_files(dirs=[tmp_path])}
    assert "fanqie_female_read_ranks_20260907.json" in names
    assert not any(n.startswith("fanqie_drama_ranks_") for n in names)


def test_drama_parse_heat():
    assert DR.parse_heat("7975万热") == ("7975万热", 79750000)
    assert DR.parse_heat("123热") == ("123热", 123)
    assert DR.parse_heat("") == ("", 0)