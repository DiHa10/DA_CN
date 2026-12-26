"""Các lỗi An báo ngày 26/12/2026 (TC-01, 02, 04 đến 08) và các lỗi tìm thêm cùng ngày.
TC-03 nằm ở giao diện, đã sửa trong frontend/lib/clipboard.ts."""

import inspect
import io
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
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
from app.services import apify, llm, nlp, weekly_report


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


# ---- tìm thêm khi bắn dữ liệu xấu vào mọi API ----

BIG = 10**20


@pytest.mark.parametrize("method, path, kwargs", [
    ("GET", f"/stores/{BIG}/dashboard", {}),
    ("PUT", "/stores/{sid}/reviews/%s/reply" % BIG, {"json": {"reply_text": "x"}}),
    ("GET", "/stores/{sid}/reviews", {"params": {"offset": BIG}}),
    ("GET", "/stores/{sid}/reviews", {"params": {"date_from": "0001-01-01"}}),
    ("GET", "/stores/{sid}/reviews", {"params": {"date_to": "9999-12-31"}}),
])
def test_values_the_database_cannot_hold_are_422(client, method, path, kwargs):
    h, sid, _ = setup(client)
    r = client.request(method, path.replace("{sid}", str(sid)), headers=h, **kwargs)
    assert (r.status_code, r.json()["detail"]) == (422, "Dữ liệu gửi lên không hợp lệ")


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite lưu được ký tự NUL")
def test_nul_outside_reviews_is_422(client):
    h, sid, base = setup(client)
    assert client.get(base, params={"q": "a\0b"}, headers=h).status_code == 422
    assert client.post("/auth/login", data={"username": "a\0b", "password": "x"}).status_code == 422
    assert client.post("/stores", json={"name": "a\0b", "slug": "quan-nul"}, headers=h).status_code == 422


def test_action_day_far_in_the_past_cannot_break_the_list(client):
    h, sid, _ = setup(client)
    url = f"/stores/{sid}/actions"
    assert client.post(url, json={"day": "0001-01-01", "note": "gõ nhầm năm"}, headers=h).status_code == 422
    assert client.get(url, headers=h).json() == []


def test_names_and_notes_cannot_be_only_spaces(client):
    h, sid, _ = setup(client)
    assert client.post("/stores", json={"name": "   ", "slug": "quan-trong"}, headers=h).status_code == 422
    assert client.post(f"/stores/{sid}/actions", json={"day": "2026-12-01", "note": "    "}, headers=h).status_code == 422
    assert client.post("/stores", json={"name": " Phở ", "slug": "quan-pho"}, headers=h).json()["name"] == "Phở"


def test_very_long_external_id_still_imports_and_dedups(client):
    h, _, base = setup(client)
    csv = f"content,external_id\nMón ngon,{'x' * 300}\n".encode()
    for expected in ({"imported": 1, "skipped": 0}, {"imported": 0, "skipped": 1}):
        assert client.post(f"{base}/import", files={"file": ("r.csv", csv)}, headers=h).json() == expected


def test_loading_more_skips_nothing_after_handling_complaints(client):
    h, _, base = setup(client)
    # nhiều dòng cùng giờ: phải so cả id
    rows = "".join(f"Bàn {i} phục vụ chậm quá,2026-12-0{1 + i // 5}\n" for i in range(15))
    client.post(f"{base}/import", files={"file": ("r.csv", f"content,created_at\n{rows}".encode())}, headers=h)
    q = {"complaint": True, "status": "open", "limit": 4}
    page = client.get(base, params=q, headers=h).json()
    seen = [r["id"] for r in page]
    for r in page[:3]:
        client.put(f"{base}/{r['id']}/status", json={"status": "done"}, headers=h)
    for _ in range(5):  # 11 dòng còn lại, mỗi trang 4: 3 trang là hết
        seen += [r["id"] for r in client.get(base, params={**q, "before": seen[-1]}, headers=h).json()]
    assert len(seen) == len(set(seen)) == 15


def test_ai_connection_lost_midway_is_explained(monkeypatch):
    def drop(request):
        raise httpx.ReadError("connection reset", request=request)

    monkeypatch.setattr(llm, "_client", httpx.Client(base_url=llm.OLLAMA_URL, transport=httpx.MockTransport(drop)))
    with pytest.raises(llm.LLMError, match="Mất kết nối"):
        llm.generate_json("s", "p", {})


def test_one_store_failing_does_not_block_other_weekly_reports(client, monkeypatch):
    h, first, _ = setup(client)
    second = client.post("/stores", json={"name": "Quán hai", "slug": "quan-hai"}, headers=h).json()["id"]
    for sid in (first, second):
        client.put(f"/stores/{sid}/report-settings", json={"report_email": "chu@example.test", "weekly_report": True}, headers=h)
    sent = []

    def deliver(message, slug):
        if not sent and slug != "quan-hai":
            raise ValueError("lỗi lạ")
        sent.append(slug)

    monkeypatch.setattr(weekly_report, "deliver", deliver)
    monkeypatch.setattr(weekly_report, "is_due", lambda store, now: True)
    assert weekly_report.send_due() == 1 and sent == ["quan-hai"]
