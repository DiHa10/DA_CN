"""File quán tự làm: ô mã chỉ có dấu cách, số sao ghi kèm chữ."""

import pytest
from conftest import auth_headers


@pytest.fixture
def shop(client):
    headers = auth_headers(client)
    store = client.post("/stores", headers=headers, json={"name": "Quán", "slug": "quan-a"}).json()
    return client, headers, store["id"], f"/stores/{store['id']}"


def _import(shop, csv):
    client, headers, _, base = shop
    result = client.post(f"{base}/reviews/import", headers=headers, files={"file": ("a.csv", csv.encode())}).json()
    return result, {r["content"]: r["rating"] for r in client.get(f"{base}/reviews", headers=headers).json()}


def test_blank_ids_are_not_duplicates(shop):
    result, rows = _import(shop, "content,external_id\nPhở ngon, \nBún dở, \nCơm ổn, a1\nCơm ổn,a1 \n")
    assert result == {"imported": 3, "skipped": 1}  # hai dòng mã trống là hai đánh giá; "a1" thừa dấu cách vẫn là một mã
    assert set(rows) == {"Phở ngon", "Bún dở", "Cơm ổn"}


def test_reads_stars_written_with_text(shop):
    cells = {"5": 5, "4.0": 4, '"4,0"': 4, "5 sao": 5, "3/5": 3, "2 ★": 2, "10/10": None, "0": None, "6 sao": None, "tốt": None}
    _, rows = _import(shop, "content,rating\n" + "".join(f"Món số {i} ngon,{c}\n" for i, c in enumerate(cells)))
    assert [rows[f"Món số {i} ngon"] for i in range(len(cells))] == list(cells.values())
