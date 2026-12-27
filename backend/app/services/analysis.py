import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..labels import QUICK_TAG_BY_ID
from ..models import Review, ReviewAnalysis, ReviewAspect
from . import spam
from .nlp import analyze_batch, overall

BATCH_SIZE = 128  # mỗi lô phải quét lại review quanh đó để tìm trùng, nên lô nhỏ quá thì chậm; model tự chia tiếp thành 32


def analyze_pending() -> int:
    """Phân tích các review chưa có kết quả: phần bị bỏ dở khi server restart giữa chừng hoặc model lỗi."""
    with SessionLocal() as db:
        ids = list(db.scalars(select(Review.id).outerjoin(ReviewAnalysis).where(ReviewAnalysis.review_id.is_(None))))
    if ids:
        analyze_reviews(ids)
    return len(ids)


def analyze_reviews(review_ids: list[int]) -> None:
    """Chạy trong BackgroundTasks: phân tích và lưu kết quả, ghi đè kết quả cũ.
    Một lô lỗi (model hết bộ nhớ, quán vừa bị xóa) không được bỏ rơi các lô sau: chúng sẽ đứng ở "Đang phân tích…" tới lần khởi động lại."""
    with SessionLocal() as db:
        for i in range(0, len(review_ids), BATCH_SIZE):
            batch = review_ids[i:i + BATCH_SIZE]
            try:
                _analyze_batch(db, batch)
            except Exception:
                db.rollback()
                log = logging.getLogger(__name__)
                log.exception("analysis of %s reviews failed, retrying one by one", len(batch))
                for review_id in batch:
                    try:
                        _analyze_batch(db, [review_id])
                    except Exception as e:
                        db.rollback()
                        log.warning("review %s not analyzed: %s", review_id, e)


def _analyze_batch(db: Session, review_ids: list[int]) -> None:
    reviews = db.scalars(select(Review).where(Review.id.in_(review_ids))).all()
    for review, result in zip(reviews, analyze_batch([r.text for r in reviews], [r.rating for r in reviews])):
        review.analysis = ReviewAnalysis(sentiment=result["sentiment"], confidence=result["confidence"])
        review.aspects = [ReviewAspect(aspect=a, sentiment=s) for a, s in result["aspects"].items()]
        if review.quick_tags:
            apply_quick_tags(review)
        if review.corrections:  # phân tích lại không được xóa công người đã sửa nhãn
            apply_corrections(review)
    spam.flag_reviews(db, reviews)  # cần kết quả cảm xúc để so với số sao
    db.commit()


def apply_quick_tags(review: Review) -> None:
    """Khách tự bấm "phục vụ chậm" thì đó là nhãn chắc chắn: đè lên nhãn model ở khía cạnh đó. Không commit."""
    labels = {a.aspect: a.sentiment for a in review.aspects}
    labels.update({QUICK_TAG_BY_ID[t][1]: QUICK_TAG_BY_ID[t][2] for t in review.quick_tags or [] if t in QUICK_TAG_BY_ID})
    review.aspects = [ReviewAspect(aspect=a, sentiment=s) for a, s in labels.items()]
    review.analysis.sentiment = overall(labels, review.rating, review.text)


def apply_corrections(review: Review) -> None:
    """Đè nhãn người sửa lên nhãn model, rồi tính lại cảm xúc cả review. Không commit."""
    labels = {a.aspect: a.sentiment for a in review.aspects}
    for c in review.corrections:
        if c.human_label == "none":
            labels.pop(c.aspect, None)
        else:
            labels[c.aspect] = c.human_label
    fixed = {c.aspect for c in review.corrections}
    review.aspects = [ReviewAspect(aspect=a, sentiment=s, corrected=a in fixed) for a, s in labels.items()]
    if review.analysis:
        review.analysis.sentiment = overall(labels, review.rating, review.text)
