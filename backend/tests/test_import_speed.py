"""Nhập file lớn: tìm đánh giá trùng không được nạp lại cả nghìn review cho mỗi lô."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import event, select

from app.db import SessionLocal
from app.models import Review, Store
from app.services.analysis import analyze_reviews
from app.services.spam import NEAR_LIMIT


def _text(i: int) -> str:
    # chữ số lặp ("111") bị rút gọn khi so trùng nên đánh số kiểu bàn 3c
    return f"Bàn {i // 26}{chr(97 + i % 26)} ngon nhưng phục vụ quá chậm và nhân viên lơ là"


def _store_with(db, contents: list[str]) -> list[int]:
    store = Store(name="Quán", slug="quan-a")
    db.add(store)
    db.flush()
    now = datetime.now(timezone.utc)
    reviews = [Review(store_id=store.id, source="csv", content=c, created_at=now - timedelta(minutes=i)) for i, c in enumerate(contents)]
    db.add_all(reviews)
    db.commit()
    return [r.id for r in reviews]


def test_each_review_is_loaded_about_once(client):
    n = NEAR_LIMIT * 2
    with SessionLocal() as db:
        ids = _store_with(db, [_text(i) for i in range(n)])
    loaded = []
    listener = lambda target, context: loaded.append(1)  # noqa: E731 -- giữ target thì phiên không phải nạp lại, đếm sai
    event.listen(Review, "load", listener)
    try:
        analyze_reviews(ids)
    finally:
        event.remove(Review, "load", listener)
    assert len(loaded) <= n * 1.5


def test_copies_in_other_batches_are_still_flagged(client):
    """Bản trùng nằm ở lô đã phân tích xong từ trước vẫn phải được gắn cờ cùng bản đến sau."""
    n = NEAR_LIMIT * 2
    contents = [_text(i) for i in range(n)]
    contents[-1] = contents[0]
    with SessionLocal() as db:
        ids = _store_with(db, contents)
    analyze_reviews(ids)
    with SessionLocal() as db:
        flagged = {r.id: r.spam_reasons for r in db.scalars(select(Review).where(Review.spam_reasons.is_not(None)))}
    assert flagged == {ids[0]: ["duplicate"], ids[-1]: ["duplicate"]}
