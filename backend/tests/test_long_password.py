from app.db import SessionLocal
from app.models import User
from app.security import hash_password
from tests.conftest import auth_headers

LONG = "mật khẩu rất dài của quán ăn ngon " * 2  # 68 ký tự nhưng hơn 72 byte vì chữ có dấu


def test_password_beyond_bcrypt_limit_is_rejected(client):
    """bcrypt bỏ qua phần sau byte 72: nhận mật khẩu này thì gõ sai phần đuôi vẫn đăng nhập được."""
    r = client.post("/auth/register", json={"email": "a@x.vn", "password": LONG + "ĐÚNG"})
    assert r.status_code == 422 and "quá dài" in r.json()["detail"][0]["msg"]
    h = auth_headers(client)
    assert client.post("/auth/change-password", json={"current_password": "12345678", "new_password": LONG}, headers=h).status_code == 422
    assert client.post("/auth/reset", json={"token": "x", "password": LONG}).status_code == 422
    assert client.post("/auth/register", json={"email": "b@x.vn", "password": "a" * 72}).status_code == 201


def test_old_account_with_long_password_can_still_log_in(client):
    with SessionLocal() as db:
        db.add(User(email="cu@x.vn", password_hash=hash_password(LONG)))
        db.commit()
    assert client.post("/auth/login", data={"username": "cu@x.vn", "password": LONG}).status_code == 200
