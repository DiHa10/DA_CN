import time
from threading import Thread

import pytest

from app.db import engine
from app.routers import stores
from tests.conftest import auth_headers


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite không khóa dòng")
@pytest.mark.parametrize("action", ["delete", "demote"])
def test_two_owners_removing_each_other_leaves_one(client, monkeypatch, action):
    """Cả hai yêu cầu cùng thấy "còn hai chủ quán" rồi cùng xóa: quán không còn ai vào được."""
    emails = ("a@test.vn", "b@test.vn")
    heads = [auth_headers(client, e) for e in emails]
    sid = client.post("/stores", json={"name": "Quán A", "slug": "quan-a"}, headers=heads[0]).json()["id"]
    members = client.post(f"/stores/{sid}/members", json={"email": emails[1], "role": "owner"}, headers=heads[0]).json()
    ids = {m["email"]: m["user_id"] for m in members}

    check = stores._keep_an_owner

    def check_then_wait(*args):
        check(*args)
        time.sleep(0.5)  # đủ lâu để yêu cầu kia cũng đi tới bước kiểm tra

    monkeypatch.setattr(stores, "_keep_an_owner", check_then_wait)
    codes = []

    def remove(headers, user_id):
        url = f"/stores/{sid}/members/{user_id}"
        r = client.delete(url, headers=headers) if action == "delete" else client.patch(url, json={"role": "staff"}, headers=headers)
        codes.append(r.status_code)

    threads = [Thread(target=remove, args=(heads[0], ids[emails[1]])), Thread(target=remove, args=(heads[1], ids[emails[0]]))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [200, 400]
