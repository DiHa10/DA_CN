from datetime import datetime, timezone
from email.message import EmailMessage

from fastapi import BackgroundTasks

from app.db import SessionLocal
from app.models import Review, ReviewAnalysis, Store
from app.routers import auth
from app.schemas import ForgotIn
from app.services import weekly_report
from tests.conftest import auth_headers


def test_weekly_rate_ignores_reviews_not_analysed_yet(client):
    """2 review tiêu cực, 2 review chưa phân tích: tỉ lệ là 100% như trang Tổng quan, không phải 50%."""
    h = auth_headers(client)
    sid = client.post("/stores", json={"name": "Quán A", "slug": "quan-a"}, headers=h).json()["id"]
    with SessionLocal() as db:
        for analysed in (True, True, False, False):
            db.add(Review(store_id=sid, source="qr", content="Phục vụ chậm", created_at=datetime(2026, 10, 21, tzinfo=timezone.utc),
                          analysis=ReviewAnalysis(sentiment="negative", confidence=0.9) if analysed else None))
        db.commit()
        store = db.get(Store, sid)
        store.report_email = "chu@quan.vn"
        mail = weekly_report.build(db, store, datetime(2026, 10, 26, 2, tzinfo=timezone.utc))
    text = mail.get_body(("plain",)).get_content()
    assert "Đánh giá mới: 4" in text and "Tỉ lệ tiêu cực: 100,0%" in text


def test_two_emails_in_the_same_second_are_both_kept(monkeypatch, tmp_path):
    monkeypatch.setattr(weekly_report, "OUTBOX", tmp_path)
    for _ in range(3):
        weekly_report.deliver(EmailMessage(), "reset")
    assert len(list(tmp_path.glob("*-reset-*.eml"))) == 3


def test_forgot_answers_before_sending(client, monkeypatch):
    """Chờ gửi xong mới trả lời thì email có tài khoản trả lời chậm hơn hẳn email không có: lộ ai đã đăng ký."""
    auth_headers(client, "co@test.vn")
    sent = []
    monkeypatch.setattr(auth, "deliver", lambda msg, slug: sent.append(msg["To"]))
    tasks = BackgroundTasks()
    with SessionLocal() as db:
        assert auth.forgot_password(ForgotIn(email="co@test.vn"), tasks, db) == {"ok": True}
    assert sent == [] and len(tasks.tasks) == 1
    client.post("/auth/forgot", json={"email": "co@test.vn"})
    assert sent == ["co@test.vn"]
