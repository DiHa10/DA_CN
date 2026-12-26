"""CSV gõ tay hay lệch cột: dấu phẩy dư ở cuối dòng, lời khách có dấu phẩy mà quên ngoặc kép."""

import pytest
from conftest import auth_headers


@pytest.fixture
def upload(client):
    headers = auth_headers(client)
    store = client.post("/stores", headers=headers, json={"name": "Quán", "slug": "quan-a"}).json()
    base = f"/stores/{store['id']}/reviews"

    def run(text):
        res = client.post(f"{base}/import", headers=headers, files={"file": ("danh-gia.csv", text.encode())})
        return res, {r["content"]: r["rating"] for r in client.get(base, headers=headers).json()}

    return run


def test_trailing_comma_keeps_the_content(upload):
    """Trước đây pandas lấy cột nội dung làm chỉ mục: số sao thành nội dung rồi bị bỏ, không báo gì."""
    res, saved = upload("content,rating\nPhở ngon lắm,5,\nBún dở tệ,1,\n")
    assert res.status_code == 201
    assert saved == {"Phở ngon lắm": 5, "Bún dở tệ": 1}


@pytest.mark.parametrize("text, line", [
    ("content,rating\nPhở ngon, rẻ,5\nBún dở, đắt,1\n", 2),  # dòng nào cũng lệch: trước đây chỉ lưu nửa câu sau
    ("content,rating\nPhở ngon,5\nBún dở, đắt,1\n", 3),
])
def test_unquoted_comma_names_the_line(upload, text, line):
    res, saved = upload(text)
    assert res.status_code == 400
    assert f"Dòng {line} " in res.json()["detail"] and "ngoặc kép" in res.json()["detail"]
    assert saved == {}


@pytest.mark.parametrize("text", [
    'content,rating\n"Phở ngon, rẻ",5\n',
    "content;rating\nPhở ngon, rẻ;5\n",
    '\ufeffcontent,rating\r\n"Phở ngon, rẻ",5\r\n',
])
def test_valid_files_still_work(upload, text):
    res, saved = upload(text)
    assert res.status_code == 201
    assert saved == {"Phở ngon, rẻ": 5}


def test_short_rows_and_line_breaks_still_work(upload):
    res, saved = upload('content,rating\nPhở ngon\n"Bún dở\nđợi lâu",1\n')
    assert res.status_code == 201
    assert saved == {"Phở ngon": None, "Bún dở\nđợi lâu": 1}
