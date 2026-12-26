import io
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest
from fastapi import HTTPException

from app.db import SessionLocal
from app.models import Review, Store
from app.routers import reviews as reviews_router
from tests.conftest import auth_headers


@pytest.fixture
def shop(client):
    h = auth_headers(client)
    sid = client.post("/stores", json={"name": "Quán A", "slug": "quan-a"}, headers=h).json()["id"]
    base = f"/stores/{sid}/reviews"

    class Shop:
        id = sid

        def upload(self, data, name="r.csv"):
            return client.post(f"{base}/import", files={"file": (name, data if isinstance(data, bytes) else data.encode())}, headers=h)

        def rows(self, **params):
            return client.get(base, params=params, headers=h).json()

        def get(self, path):
            return client.get(f"/stores/{sid}{path}", headers=h)

    return Shop()


@pytest.mark.parametrize("kind", ["csv", "xlsx"])
def test_numeric_ids_still_match_when_a_cell_is_blank(shop, kind):
    """Cột external_id toàn số, lần sau có thêm dòng trống mã: các dòng cũ vẫn phải bị bỏ qua, không nhập trùng."""
    def file(rows):
        df = pd.DataFrame(rows, columns=["content", "external_id", "author"], dtype=object)
        if kind == "csv":
            return df.to_csv(index=False).encode(), "r.csv"
        buf = io.BytesIO()
        df.to_excel(buf, index=False)
        return buf.getvalue(), "r.xlsx"

    assert shop.upload(*file([["Phở ngon", 123, 912345678]])).json() == {"imported": 1, "skipped": 0}
    assert shop.upload(*file([["Phở ngon", 123, 912345678], ["Bún dở", None, None]])).json() == {"imported": 1, "skipped": 1}
    assert {r["author"] for r in shop.rows()} == {"912345678", None}


def test_semicolon_csv_from_vietnamese_excel(shop):
    r = shop.upload("content;rating\nPhở ngon, nước đậm;5\n".encode("utf-8-sig"))
    assert r.status_code == 201
    assert [(x["content"], x["rating"]) for x in shop.rows()] == [("Phở ngon, nước đậm", 5)]


def test_comma_csv_may_contain_semicolons(shop):
    assert shop.upload('content,rating\n"Phở ngon; giá ổn",4\n').status_code == 201
    assert shop.rows()[0]["content"] == "Phở ngon; giá ổn"


def test_old_xls_says_what_to_do(shop):
    r = shop.upload(bytes.fromhex("d0cf11e0a1b11ae1") + b"\0" * 600, "r.xls")
    assert r.status_code == 400 and ".xlsx" in r.json()["detail"]


def test_csv_in_another_encoding_says_what_to_do(shop):
    r = shop.upload("content\nCà phê ngon\n".encode("cp1252"))
    assert r.status_code == 400 and "UTF-8" in r.json()["detail"]


def test_source_is_one_the_charts_and_filters_know(shop):
    shop.upload("content,source\nPhở ngon,Google Maps\nBún ngon,GOOGLE\nMì ngon,Facebook\nCơm ngon,\n")
    assert {r["content"] for r in shop.rows(source="google")} == {"Phở ngon", "Bún ngon"}
    assert {r["content"] for r in shop.rows(source="csv")} == {"Mì ngon", "Cơm ngon"}


def test_future_date_is_treated_as_missing(shop):
    future = (datetime.now(timezone.utc) + timedelta(days=400)).date().isoformat()
    shop.upload(f"content,created_at\nPhở ngon,{future}\nBún ngon,2026-01-05\n")
    days = {r["content"]: datetime.fromisoformat(r["created_at"]) for r in shop.rows()}
    assert days["Phở ngon"] <= datetime.now(timezone.utc)
    assert days["Bún ngon"].astimezone(timezone.utc).date().isoformat() == "2026-01-04"  # 00:00 giờ VN


def test_same_file_imported_twice_at_once(shop, monkeypatch):
    """Hai yêu cầu cùng đọc danh sách mã đã có trước khi bên kia lưu: trước đây bên lưu sau nhận lỗi 500."""
    rows = [{"content": "Phở ngon", "external_id": "g1"}]
    with SessionLocal() as first, SessionLocal() as second:
        add_all = second.add_all

        def other_request_saves_first(items):
            reviews_router.import_rows(first, first.get(Store, shop.id), rows)
            add_all(items)

        monkeypatch.setattr(second, "add_all", other_request_saves_first)
        with pytest.raises(HTTPException) as e:
            reviews_router.import_rows(second, second.get(Store, shop.id), rows)
        assert e.value.status_code == 409
        assert second.query(Review).count() == 1


def test_export_filename_uses_vietnam_date(shop, monkeypatch):
    # 02:00 sáng 5/11 ở Việt Nam, máy chủ chạy giờ UTC vẫn là 4/11
    monkeypatch.setattr(reviews_router, "utcnow", lambda: datetime(2026, 11, 4, 19, tzinfo=timezone.utc))
    assert "2026-11-05.xlsx" in shop.get("/reviews/export.xlsx").headers["content-disposition"]
