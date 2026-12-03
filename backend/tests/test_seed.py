from sqlalchemy import func, select

import seed
from app.db import SessionLocal
from app.models import Review, Store, StoreAction
from tests.conftest import auth_headers


def test_seed_takes_password_and_phone_from_env(client, monkeypatch, capsys):
    monkeypatch.setattr(seed, "STORES", seed.STORES[2:])  # một quán nhỏ là đủ
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    monkeypatch.delenv("DEMO_PHONE", raising=False)
    login = lambda pw: client.post("/auth/login", data={"username": seed.EMAIL, "password": pw}).status_code
    phone = lambda: client.get("/public/stores/pho-ngon-binh-thanh").json()["zalo_phone"]

    seed.main(reset=False)
    first = capsys.readouterr().out.split(f"Mật khẩu của {seed.EMAIL}: ")[1].splitlines()[0]
    assert login(first) == 200 and phone() is None

    monkeypatch.setenv("DEMO_PASSWORD", "mat-khau-moi")
    monkeypatch.setenv("DEMO_PHONE", "0912 345 678")
    seed.main(reset=True)
    assert login("mat-khau-moi") == 200 and login(first) == 401 and phone() == "0912345678"


def test_seed_creates_demo_stores_and_reset_keeps_others(client):
    h = auth_headers(client)  # tài khoản khác, có quán riêng: --reset không được đụng tới
    other = client.post("/stores", json={"name": "Quán khác", "slug": "quan-khac"}, headers=h).json()["id"]

    seed.main(reset=False)
    seed.main(reset=True)
    with SessionLocal() as db:
        stores = {s.slug: s.id for s in db.scalars(select(Store))}
        assert set(stores) == {"quan-khac", "pho-ngon-q1", "pho-ngon-thu-duc", "pho-ngon-binh-thanh"} and stores["quan-khac"] == other
        count = lambda slug: db.scalar(select(func.count()).select_from(Review).where(Review.store_id == stores[slug]))
        assert count("pho-ngon-q1") > 300 and count("pho-ngon-binh-thanh") < 150  # chạy lại không nhân đôi dữ liệu
        assert db.scalar(select(func.count()).select_from(StoreAction).where(StoreAction.store_id == stores["pho-ngon-q1"])) == 2
        # chỉ 3 bản chép cố ý bị nghi spam; câu ghép từ mẫu không được trùng nhau
        flagged = db.scalars(select(Review).where(Review.spam_reasons.is_not(None))).all()
        assert len(flagged) == 3 and {r.client_hash for r in flagged} == {"seed-spam"}
