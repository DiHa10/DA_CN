"""Hai yêu cầu chạy cùng lúc không được phá kết quả của nhau."""

import sys
import threading

import pytest
from conftest import auth_headers
from fastapi import HTTPException
from sqlalchemy import event

from app.db import engine
from app.ratelimit import SlidingWindow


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
