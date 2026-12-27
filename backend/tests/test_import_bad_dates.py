from conftest import auth_headers


def test_unreadable_dates_are_reported(client):
    """Ngày không đọc được tính là hôm nay: phải nói ra, nếu không đánh giá cũ âm thầm nằm trong "7 ngày qua"."""
    headers = auth_headers(client)
    sid = client.post("/stores", json={"name": "Quán", "slug": "quan-a"}, headers=headers).json()["id"]

    def upload(*dates):
        csv = "content,created_at\n" + "".join(f"Phở ngon {i},{d}\n" for i, d in enumerate(dates))
        return client.post(f"/stores/{sid}/reviews/import", files={"file": ("a.csv", csv.encode())}, headers=headers).json()

    assert upload("2026-01-05", "hôm qua", "45/13/2026", "", " ", "05/01/2999") == {"imported": 6, "skipped": 0, "bad_dates": 3}
    assert upload("2026-01-05", "") == {"imported": 2, "skipped": 0}  # để trống là không ghi ngày, không phải ghi sai
