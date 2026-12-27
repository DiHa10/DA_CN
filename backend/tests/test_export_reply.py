import io

import pandas as pd
from conftest import auth_headers


def test_excel_has_the_reply(client):
    headers = auth_headers(client)
    sid = client.post("/stores", json={"name": "Quán", "slug": "quan-a"}, headers=headers).json()["id"]
    base = f"/stores/{sid}/reviews"
    ids = [client.post(base, json={"content": text}, headers=headers).json()["id"] for text in ("Phục vụ chậm", "Phở ngon")]
    replied = client.put(f"{base}/{ids[0]}/reply", json={"reply_text": "=Quán xin lỗi ạ"}, headers=headers).json()
    rows = pd.read_excel(io.BytesIO(client.get(f"{base}/export.xlsx", headers=headers).content), keep_default_na=False).set_index("Nội dung")
    assert rows.loc["Phục vụ chậm", "Quán trả lời"] == "'=Quán xin lỗi ạ"  # không thành công thức khi mở bằng Excel
    assert len(rows.loc["Phục vụ chậm", "Ngày trả lời"]) == 10 and replied["replied_at"]
    assert (rows.loc["Phở ngon", "Quán trả lời"], rows.loc["Phở ngon", "Ngày trả lời"]) == ("", "")
