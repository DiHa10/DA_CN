"""Biểu đồ theo tuần: tuần không có góp ý vẫn phải có chỗ, nếu không khoảng cách giữa các cột nói sai thời gian."""

from datetime import date, datetime, timedelta, timezone

from conftest import auth_headers

from app.db import SessionLocal
from app.models import Review, ReviewAnalysis
from app.routers.dashboard import MAX_WEEKS, _weeks


def test_quiet_weeks_are_in_the_trend(client):
    headers = auth_headers(client)
    store = client.post("/stores", headers=headers, json={"name": "Quán", "slug": "quan-a"}).json()["id"]
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        db.add_all([Review(store_id=store, source="csv", content="Phở ngon", rating=5, created_at=now - timedelta(weeks=w),
                           analysis=ReviewAnalysis(sentiment="positive", confidence=0.9)) for w in (0, 5)])
        db.commit()
    trend = client.get(f"/stores/{store}/dashboard", headers=headers).json()["trend"]
    days = [date.fromisoformat(w["week_start"]) for w in trend]
    assert [b - a for a, b in zip(days, days[1:])] == [timedelta(weeks=1)] * 5
    assert [w["positive"] for w in trend] == [1, 0, 0, 0, 0, 1]
    assert trend[2] == {"week_start": days[2].isoformat(), "positive": 0, "neutral": 0, "negative": 0,
                        "sources": {}, "rated": 0, "aspects": {}, "avg_rating": None}


def test_no_reviews_and_mistyped_year():
    assert _weeks([]) == []
    far = ["2026-01-05", "1900-01-01"]  # năm gõ nhầm: không điền 6.500 tuần trống
    assert _weeks(far) == sorted(far)
    assert len(_weeks(["2026-01-05", (date(2026, 1, 5) + timedelta(weeks=MAX_WEEKS - 1)).isoformat()])) == MAX_WEEKS
