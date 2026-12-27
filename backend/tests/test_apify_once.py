"""Mỗi lần chạy Apify tốn tiền thật: hai người cùng bấm Lấy đánh giá thì chỉ được chạy một lần."""

import threading
import time
from pathlib import Path

import httpx
import pytest
from conftest import auth_headers

from app.db import engine
from app.services import apify


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite không khóa dòng")
def test_two_clicks_start_one_paid_run(client, monkeypatch):
    headers = auth_headers(client)
    sid = client.post("/stores", json={"name": "Quán", "slug": "quan-a"}, headers=headers).json()["id"]
    started, codes = [], []

    def fake(req):
        if req.method == "POST":
            started.append(1)
            time.sleep(0.5)  # Apify nhận lệnh mất một lúc: yêu cầu kia đi tới bước kiểm tra trong lúc này
            # khách vẫn gửi góp ý được trong lúc chờ
            assert client.post("/public/stores/quan-a/reviews", json={"content": "Phở ngon"}).status_code == 201
            return httpx.Response(201, json={"data": {"id": "run1", "defaultDatasetId": "ds1"}})
        return httpx.Response(200, json={"data": {"status": "RUNNING"}})

    monkeypatch.setattr(apify, "TRANSPORT", httpx.MockTransport(fake))
    monkeypatch.setattr(apify, "ENV_FILE", Path("khong-co-file.env"))
    monkeypatch.setenv("APIFY_TOKEN", "test")

    def click():
        codes.append(client.post(f"/stores/{sid}/google-import", headers=headers,
                                 json={"url": "https://www.google.com/maps/place/Quan/@10.8,106.7,17z"}).status_code)

    threads = [threading.Thread(target=click) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [201, 409] and len(started) == 1
