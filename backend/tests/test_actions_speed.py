from datetime import datetime, timedelta, timezone

from sqlalchemy import event

from app.db import SessionLocal, engine
from app.models import Review, ReviewAnalysis, ReviewAspect
from app.timeutil import vn_date
from tests.conftest import auth_headers


def test_actions_count_in_sql(client):
    """Mở Tổng quan không được nạp lại toàn bộ review cho từng mốc cải thiện."""
    h = auth_headers(client)
    sid = client.post("/stores", json={"name": "Quán A", "slug": "quan-a"}, headers=h).json()["id"]
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        for i in range(1100):  # quá 1.000 review thì nạp kèm nhãn phải chia nhiều truy vấn
            db.add(Review(store_id=sid, source="csv", content="Phục vụ chậm", created_at=now - timedelta(hours=i),
                          analysis=ReviewAnalysis(sentiment="negative", confidence=0.9),
                          aspects=[ReviewAspect(aspect="service", sentiment="negative"), ReviewAspect(aspect="food", sentiment="positive")]))
        db.add(Review(store_id=sid, source="csv", content="Chưa phân tích", created_at=now))
        db.commit()
    for aspect in [None, "service", "food"] * 4:
        body = {"day": (vn_date(now) - timedelta(days=10)).isoformat(), "aspect": aspect, "note": "Thêm người"}
        assert client.post(f"/stores/{sid}/actions", json=body, headers=h).status_code == 201

    queries = []
    count = lambda *args: queries.append(args[2])  # noqa: E731
    event.listen(engine, "before_cursor_execute", count)
    try:
        rows = client.get(f"/stores/{sid}/actions", headers=h).json()
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert len(rows) == 12 and len(queries) <= 20
    for r in rows:
        before, after = r["before"], r["after"]
        assert after["mentions"] > 200 and before["mentions"] == 28 * 24
        assert after["negative"] == (0 if r["aspect"] == "food" else after["mentions"])
