from conftest import auth_headers


def test_review_no_longer_suspected_counts_again(client):
    """Ẩn vì "Số sao ngược nội dung", sau đó quản lý sửa nhãn máy đoán sai: hết nghi spam thì không được nằm ẩn mãi."""
    headers = auth_headers(client)
    sid = client.post("/stores", json={"name": "Quán", "slug": "quan-a"}, headers=headers).json()["id"]
    base = f"/stores/{sid}/reviews"
    client.post(base, json={"content": "Phục vụ chậm, đồ ăn dở tệ", "rating": 5}, headers=headers)
    review = client.get(base, headers=headers).json()[0]
    assert review["spam_reasons"] == ["rating_mismatch"]
    url = f"{base}/{review['id']}"
    assert client.put(f"{url}/hidden", json={"hidden": True}, headers=headers).json()["hidden"]
    seen = [client.put(f"{url}/aspects/{a['aspect']}", json={"sentiment": "positive"}, headers=headers).json() for a in review["aspects"]]
    assert all(r["hidden"] == bool(r["spam_reasons"]) for r in seen)  # còn nghi spam thì vẫn ẩn
    assert not seen[-1]["spam_reasons"] and not seen[-1]["hidden"]
    assert client.get(f"/stores/{sid}/dashboard", headers=headers).json()["total"] == 1
