"""Chuỗi quán: nhiều chi nhánh cùng tên trên Google Maps vẫn phải ra mỗi quán một file."""

import csv
import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "ml" / "scrape" / "apify_to_csv.py"


def test_branches_with_the_same_name_get_their_own_file(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("apify_to_csv", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    rows = [{"title": "Phở Ngon", "placeId": p, "text": t, "stars": s} for p, t, s in (("p1", "ngon", 5), ("p2", "dở", 1), ("p1", "tạm", 3))]
    (tmp_path / "in.json").write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setattr(script, "OUT", tmp_path / "out")
    monkeypatch.setattr("sys.argv", ["apify_to_csv.py", str(tmp_path / "in.json")])
    script.main()
    files = {p.name: [r["content"] for r in csv.DictReader(p.open(encoding="utf-8-sig"))] for p in (tmp_path / "out").iterdir()}
    assert files == {"Phở_Ngon.csv": ["ngon", "tạm"], "Phở_Ngon_2.csv": ["dở"]}
