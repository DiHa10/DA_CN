"""Khách gõ tắt "ko", "nv": cụm bị chê ở Tổng quan và ô tìm ở trang Đánh giá phải tính cả những câu đó."""

import pytest
from conftest import auth_headers


@pytest.fixture
def shop(client):
    headers = auth_headers(client)
    store = client.post("/stores", headers=headers, json={"name": "Quán", "slug": "quan-a"}).json()
    return client, headers, store["id"], f"/stores/{store['id']}"


def _add(shop, *texts):
    client, headers, _, base = shop
    for text in texts:
        assert client.post(f"{base}/reviews", headers=headers, json={"content": text}).status_code == 201


def _search(shop, q):
    client, headers, _, base = shop
    return {r["content"] for r in client.get(f"{base}/reviews", headers=headers, params={"q": q, "complaint": True}).json()}


def test_phrase_counts_teencode_and_opens_the_same_reviews(shop):
    client, headers, _, base = shop
    texts = ["Nv phục vụ chậm, đồ ăn ko ngon", "đồ ăn k ngon", "Quán đồ ăn không ngon"]
    _add(shop, *texts)
    phrases = {p["phrase"]: p["count"] for p in client.get(f"{base}/dashboard", headers=headers).json()["complaints"]}
    assert phrases == {"đồ ăn không ngon": 3}
    assert len(_search(shop, "đồ ăn không ngon")) == 3
    assert _search(shop, "nhân viên phục vụ chậm") == {texts[0]}


def test_short_forms_match_whole_words_only(shop):
    _add(shop, "Phở 40k ngon mà phục vụ chậm", "Phục vụ khá chậm", "Phục vụ quá tệ, ko")
    assert _search(shop, "không ngon") == set()  # "40k ngon" không phải "không ngon"
    assert _search(shop, "phục vụ không") == set()  # "phục vụ khá" không phải "phục vụ k"
    assert _search(shop, "không") == {"Phục vụ quá tệ, ko"}
