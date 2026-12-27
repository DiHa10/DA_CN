"""Dòng "Cần chú ý" của báo cáo tuần phải chỉ đúng khía cạnh đáng lo nhất."""

from datetime import datetime, timezone

import pytest
from conftest import auth_headers

from app.db import SessionLocal
from app.models import Review, ReviewAnalysis, ReviewAspect, Store
from app.services import weekly_report


@pytest.mark.parametrize("last, this, expected", [
    ({"food": 20, "drink": 1}, {"food": 10, "drink": 1}, "Món ăn – 10 lượt chê"),  # không cái nào tăng: cái bị chê nhiều nhất
    ({"food": 20, "drink": 1}, {"food": 10, "drink": 4}, "Đồ uống – 4 lượt chê"),  # có cái tăng: cái tăng nhiều nhất
])
def test_warns_about_the_right_aspect(client, last, this, expected):
    sid = client.post("/stores", json={"name": "Quán", "slug": "quan-a"}, headers=auth_headers(client)).json()["id"]
    with SessionLocal() as db:
        for day, counts in ((3, last), (10, this)):  # thứ Ba của hai tuần liền nhau
            for aspect, n in counts.items():
                db.add_all(Review(store_id=sid, content="chê", source="qr", created_at=datetime(2026, 11, day, 5, tzinfo=timezone.utc),
                                  analysis=ReviewAnalysis(sentiment="negative", confidence=0.9),
                                  aspects=[ReviewAspect(aspect=aspect, sentiment="negative")]) for _ in range(n))
        store = db.get(Store, sid)
        store.report_email = "chu@test.vn"
        db.commit()
        msg = weekly_report.build(db, store, datetime(2026, 11, 16, 3, tzinfo=timezone.utc))
    assert f"Cần chú ý: {expected}" in msg.get_body(("plain",)).get_content()
