"""Emoji bị cắt đôi (nửa cặp surrogate) không phải chữ hợp lệ: báo lỗi nhập liệu, không phải lỗi máy chủ."""

import pytest
from conftest import auth_headers

BROKEN = rb'"ngon \ud83d"'  # JSON hợp lệ, trình duyệt gửi được


@pytest.mark.parametrize("path, body", [
    ("/public/stores/quan-a/reviews", b'{"content": %s}'),
    ("/auth/register", b'{"email": %s, "password": "12345678"}'),
    ("/stores", b'{"name": %s, "slug": "quan-b"}'),
])
def test_broken_emoji_is_a_bad_request(client, path, body):
    headers = auth_headers(client)
    client.post("/stores", json={"name": "Quán", "slug": "quan-a"}, headers=headers)
    client._transport.raise_server_exceptions = False
    r = client.post(path, content=body % BROKEN, headers={**headers, "content-type": "application/json"})
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"][0] == "body"  # giao diện dựa vào loc để nói ô nào sai


def test_error_does_not_echo_the_password(client):
    r = client.post("/auth/register", json={"email": "a@test.vn", "password": "bimat"})
    assert r.status_code == 422 and "bimat" not in r.text
