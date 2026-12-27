"""Hai yêu cầu chạy cùng lúc không được phá kết quả của nhau."""

import sys
import threading

import pytest
from conftest import auth_headers
from fastapi import HTTPException
from sqlalchemy import event

from app.db import SessionLocal, engine
from app.models import ScrapeJob
from app.ratelimit import SlidingWindow
from app.services import apify


@pytest.fixture
def shop(client):
    headers = auth_headers(client)
    store = client.post("/stores", headers=headers, json={"name": "Quán", "slug": "quan-a"}).json()
    return client, headers, store["id"], f"/stores/{store['id']}"


def _run(targets) -> None:
    threads = [threading.Thread(target=t) for t in targets]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def test_limit_holds_when_many_threads_hit_together():
    worst = 0
    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)  # đổi luồng liên tục để lộ khoảng hở giữa kiểm tra và ghi
    try:
        for _ in range(200):
            window, passed, gate = SlidingWindow(5, 60, "x"), [], threading.Barrier(12)

            def hit():
                gate.wait()
                try:
                    window.hit("k")
                    passed.append(1)
                except HTTPException:
                    pass

            _run([hit] * 12)
            worst = max(worst, len(passed))
    finally:
        sys.setswitchinterval(interval)
    assert worst == 5


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite không khóa dòng")
def test_two_people_fix_the_same_label(shop):
    client, headers, _, base = shop
    review = client.post(f"{base}/reviews", headers=headers, json={"content": "Phở ngon nhưng phục vụ chậm"}).json()
    gate = threading.Barrier(2)

    def meet(conn, cursor, statement, *_):  # cả hai cùng tới bước thêm lần sửa thì mới cho đi tiếp
        if statement.startswith("INSERT INTO aspect_corrections"):
            try:
                gate.wait(1)
            except threading.BrokenBarrierError:
                pass

    codes = []

    def fix(sentiment):
        try:
            codes.append(client.put(f"{base}/reviews/{review['id']}/aspects/price", headers=headers, json={"sentiment": sentiment}).status_code)
        except Exception as e:
            codes.append(type(e).__name__)

    event.listen(engine, "before_cursor_execute", meet)
    try:
        _run([lambda: fix("negative"), lambda: fix("positive")])
    finally:
        event.remove(engine, "before_cursor_execute", meet)
    assert codes == [200, 200]
    aspects = client.get(f"{base}/reviews", headers=headers).json()[0]["aspects"]
    assert [a["aspect"] for a in aspects].count("price") == 1


def test_slow_poll_does_not_undo_the_import(shop, monkeypatch):
    """Tab thứ nhất còn đang chờ Apify thì tab thứ hai đã nhập xong: tab thứ nhất không được đưa về "ready"."""
    client, headers, store_id, base = shop
    items = [{"title": "Quán", "placeId": "p", "text": f"Phở ngon {i}", "stars": 5, "reviewId": f"r{i}",
              "publishedAtDate": "2026-01-05T00:00:00Z"} for i in range(3)]
    with SessionLocal() as db:
        job = ScrapeJob(store_id=store_id, url="u", max_reviews=10, run_id="r", dataset_id="d")
        db.add(job)
        db.commit()
        url = f"{base}/google-import/{job.id}"
    waiting, release, calls = threading.Event(), threading.Event(), []

    def reviews(dataset_id):
        calls.append(1)
        if len(calls) == 1:
            waiting.set()
            release.wait(10)
        return items

    monkeypatch.setattr(apify, "run_status", lambda run_id: "SUCCEEDED")
    monkeypatch.setattr(apify, "reviews", reviews)
    slow = threading.Thread(target=lambda: client.get(url, headers=headers))
    slow.start()
    assert waiting.wait(5)
    assert client.get(url, headers=headers).json()["status"] == "ready"
    assert client.post(f"{url}/confirm", headers=headers).json()["imported"] == 3
    release.set()
    slow.join()
    assert client.get(url, headers=headers).json()["status"] == "imported"
