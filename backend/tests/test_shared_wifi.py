"""Khách dùng chung Wi-Fi của quán có cùng IP: vẫn phải gửi được và không bị gắn nghi spam."""

import pytest

from conftest import auth_headers


@pytest.fixture
def send(client):
    h = auth_headers(client)
    sid = client.post("/stores", json={"name": "Phở Ngon", "slug": "pho-ngon"}, headers=h).json()["id"]

    def post(device, content="Phở ngon"):
        return client.post("/public/stores/pho-ngon/reviews", json={"content": content, "device": device}).status_code

    post.flags = lambda: [r["spam_reasons"] for r in client.get(f"/stores/{sid}/reviews", headers=h).json()]
    return post


def test_many_phones_on_one_wifi(send):
    assert [send(f"may-{i}") for i in range(8)] == [201] * 8
    assert not any(send.flags())


def test_one_phone_sending_repeatedly_is_still_caught(send):
    assert [send("may-1") for _ in range(6)] == [201] * 5 + [429]
    assert all("burst" in f for f in send.flags())
    assert send("may-2") == 201  # người khác cùng Wi-Fi không bị vạ lây


def test_without_device_falls_back_to_ip(send):
    assert [send(None) for _ in range(6)] == [201] * 5 + [429]
    assert all("burst" in f for f in send.flags())


def test_ip_cap_when_device_changes_every_time(send):
    assert [send(f"may-{i}") for i in range(21)] == [201] * 20 + [429]
