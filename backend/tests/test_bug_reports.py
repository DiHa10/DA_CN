"""Các lỗi An báo ngày 26/12/2026 (TC-01, 02, 04 đến 08). TC-03 nằm ở giao diện, đã sửa trong frontend/lib/clipboard.ts."""

import inspect
import io
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import openpyxl
import pytest
import underthesea
from conftest import auth_headers
from fastapi.testclient import TestClient
from sqlalchemy import event, update

from app.db import SessionLocal, engine
from app.main import app
from app.models import Review, ScrapeJob, Store, StoreMember, User
from app.routers import google_import, reviews
from app.services import apify, nlp


def setup(client):
    h = auth_headers(client)
    sid = client.post("/stores", json={"name": "Phở Ngon", "slug": "pho-ngon"}, headers=h).json()["id"]
    return h, sid, f"/stores/{sid}/reviews"


def excel_text(client, base, h):
    r = client.get(f"{base}/export.xlsx", headers=h)
    assert r.status_code == 200
    return [str(v) for row in openpyxl.load_workbook(io.BytesIO(r.content)).active.values for v in row if v is not None]


# TC-01
def test_control_characters_never_break_storage_or_export(client):
    h, sid, base = setup(client)
    # NUL làm PostgreSQL từ chối lưu, \x0b làm openpyxl từ chối ghi
    assert client.post("/public/stores/pho-ngon/reviews", json={"content": "Ngon\u000bnhưng\u0000chậm", "author": "An\u0007"}).status_code == 201
    csv = "content,author\n\"Đồ ăn\x0bngon\",Vũ\x01\n".encode()
    assert client.post(f"{base}/import", files={"file": ("r.csv", csv)}, headers=h).json()["imported"] == 1
    rid = client.get(base, headers=h).json()[0]["id"]
    assert client.put(f"{base}/{rid}/status", json={"status": "done", "note": "Đã\u000bgọi"}, headers=h).status_code == 200
    with SessionLocal() as db:  # dữ liệu cũ, lưu từ trước khi có bước lọc
        db.add(Review(store_id=sid, source="qr", content="Dòng\x0bcũ"))
        db.commit()
    assert {"Ngon nhưng chậm", "Đồ ăn ngon", "Đã gọi", "Dòng cũ"} <= set(excel_text(client, base, h))
    assert client.post("/public/stores/pho-ngon/reviews", json={"content": "\u000b\u000b\u000b"}).status_code == 422  # không còn chữ nào


# TC-02
def test_complaint_phrase_from_quick_tags_opens_the_same_reviews(client):
    h, sid, base = setup(client)
    for tags in (["service_bad"], ["service_bad"], ["service_good"]):
        client.post("/public/stores/pho-ngon/reviews", json={"quick_tags": tags})
    assert client.get(f"/stores/{sid}/dashboard", headers=h).json()["complaints"] == [{"phrase": "phục vụ chậm", "count": 2}]
    for q in ("phục vụ chậm", "Phục vụ CHẬM"):
        assert len(client.get(base, params={"q": q, "complaint": True, "hidden": False}, headers=h).json()) == 2
    assert client.get(base, params={"q": "service_bad"}, headers=h).json() == []  # mã nội bộ không phải chữ để tìm


# TC-04
@pytest.fixture
def ready_job(client, monkeypatch):
    h, sid, _ = setup(client)
    monkeypatch.setattr(apify, "reviews", lambda _: [{"title": "Phở", "placeId": "p", "stars": 5, "text": "Món ngon", "reviewId": "r1"}])
    with SessionLocal() as db:
        job = ScrapeJob(store_id=sid, url="x", max_reviews=10, run_id="r", dataset_id="d", status="ready", found=1)
        db.add(job)
        db.commit()
        return h, f"/stores/{sid}/google-import/{job.id}"


def test_interrupted_google_import_can_be_retried_after_restart(client, ready_job):
    h, url = ready_job
    with SessionLocal() as db:
        db.execute(update(ScrapeJob).values(status="importing"))
        db.commit()
    assert client.post(f"{url}/confirm", headers=h).status_code == 409
    with TestClient(app) as restarted:
        done = restarted.post(f"{url}/confirm", headers=h).json()
    assert (done["status"], done["imported"]) == ("imported", 1)


def test_failed_save_puts_google_import_back_to_ready(client, ready_job, monkeypatch):
    h, url = ready_job

    def broken(*_):
        raise RuntimeError("hỏng giữa chừng")

    with monkeypatch.context() as m:
        m.setattr(google_import, "import_rows", broken)
        with pytest.raises(RuntimeError):
            client.post(f"{url}/confirm", headers=h)
    assert client.get(url, headers=h).json()["status"] == "ready"
    assert client.post(f"{url}/confirm", headers=h).json()["imported"] == 1


# TC-05
def rival_saves_first(model, **values):
    """Yêu cầu khác lưu xong đúng lúc yêu cầu này đã qua bước kiểm tra trùng và sắp commit."""
    @event.listens_for(SessionLocal, "before_commit", once=True)
    def _(_session):
        with engine.begin() as c:
            c.execute(model.__table__.insert().values(**values))


def test_simultaneous_duplicates_get_409_not_500(client):
    h, sid, _ = setup(client)
    auth_headers(client, "nhanvien@test.vn")
    with SessionLocal() as db:
        staff = db.query(User).filter_by(email="nhanvien@test.vn").one().id

    rival_saves_first(User, email="trung@test.vn", password_hash="x")
    assert client.post("/auth/register", json={"email": "trung@test.vn", "password": "12345678"}).status_code == 409
    rival_saves_first(Store, name="Khác", slug="quan-trung")
    assert client.post("/stores", json={"name": "Quán", "slug": "quan-trung"}, headers=h).status_code == 409
    rival_saves_first(StoreMember, store_id=sid, user_id=staff, role="staff")
    assert client.post(f"/stores/{sid}/members", json={"email": "nhanvien@test.vn", "role": "staff"}, headers=h).status_code == 409


# TC-06
def test_word_tokenizer_is_never_entered_by_two_threads(monkeypatch):
    inside, overlaps = [], []

    def fake(text, **_):
        inside.append(1)
        time.sleep(0.01)
        overlaps.append(len(inside))
        inside.pop()
        return text.split()

    monkeypatch.setattr(underthesea, "word_tokenize", fake)
    start = threading.Barrier(6)

    def call(_):
        start.wait()
        return nlp.complaint_phrases(["phục vụ chậm"] * 2)

    with ThreadPoolExecutor(6) as ex:
        assert all(r == [{"phrase": "phục vụ chậm", "count": 2}] for r in ex.map(call, range(6)))
    assert max(overlaps) == 1


# TC-07
def test_file_import_runs_outside_the_event_loop():
    # đọc file và ghi DB là việc đồng bộ: để async def thì cả server đứng chờ
    assert not inspect.iscoroutinefunction(reviews.import_reviews)


# TC-08
@pytest.mark.parametrize("params", [{"limit": -1}, {"limit": 0}, {"offset": -1}])
def test_bad_paging_is_rejected(client, params):
    h, _, base = setup(client)
    assert client.get(base, params=params, headers=h).status_code == 422
