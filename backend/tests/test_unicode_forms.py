import unicodedata

from tests.conftest import auth_headers

NFD = unicodedata.normalize("NFD", "Phở ngon, phục vụ chậm")


def test_search_matches_both_unicode_forms(client):
    """Chữ chép từ web hoặc macOS dùng dấu tổ hợp (NFD), bàn phím tiếng Việt gõ dấu dựng sẵn (NFC): nhìn giống hệt nhau."""
    h = auth_headers(client)
    base = f"/stores/{client.post('/stores', json={'name': 'Quán A', 'slug': 'quan-a'}, headers=h).json()['id']}/reviews"
    client.post(base, json={"content": NFD}, headers=h)
    client.post(f"{base}/import", files={"file": ("r.csv", f"content\n\"{NFD}\"\n".encode())}, headers=h)
    assert client.post("/public/stores/quan-a/reviews", json={"content": NFD}).status_code == 201

    for q in ("Phở ngon", unicodedata.normalize("NFD", "Phở ngon")):
        rows = client.get(base, params={"q": q}, headers=h).json()
        assert {r["source"] for r in rows} == {"manual", "csv", "qr"}
        assert all(r["content"] == unicodedata.normalize("NFC", NFD) for r in rows)
