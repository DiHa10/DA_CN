"""Mốc cải thiện: quán ghi lại việc đã thay đổi từ ngày nào, hệ thống so tỉ lệ chê 4 tuần trước và sau mốc đó."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..labels import ASPECT_VI
from ..models import Review, ReviewAnalysis, ReviewAspect, Store, StoreAction, counted
from ..schemas import ActionIn
from ..security import manager_store, staff_store
from ..services.anomaly import z_score
from ..timeutil import vn_date, vn_day_start

router = APIRouter(prefix="/stores/{store_id}/actions", tags=["actions"])

WINDOW = timedelta(days=28)
HISTORY = timedelta(weeks=8)  # mức thường của quán, trước cửa sổ "trước mốc"
MIN_MENTIONS = 5  # mỗi bên ít hơn số lượt nhắc này thì chưa kết luận
SIGNIFICANT_Z = 1.96  # 95%: chênh lệch khó là ngẫu nhiên


def impact(db: Session, action: StoreAction, now: datetime) -> dict:
    """Lượt nhắc và lượt chê khía cạnh của mốc (hoặc tổng thể) trong 28 ngày trước và tới 28 ngày sau mốc.

    Chỉ so sánh, không chứng minh nhân quả: mùa vụ, lượng khách cũng làm tỉ lệ chê đổi. Hai chốt để bớt kết luận sai:
    - chỉ kết luận khi đủ 28 ngày sau mốc: tính lại z mỗi ngày trên cửa sổ đang dài ra thì sớm muộn cũng vượt ngưỡng do ngẫu nhiên;
    - spike_before: 28 ngày trước mốc đang cao bất thường so với 8 tuần trước đó. Quán hay ghi mốc ngay sau đợt bị chê,
      đợt cao tự hạ về mức thường (hồi quy về trung bình) nên "giảm rõ" lúc đó chưa chắc nhờ việc đã làm.
    """
    start = vn_day_start(action.day)
    end = min(start + WINDOW, now)
    # đếm trong SQL: trang Tổng quan gọi hàm này cho tới 30 mốc, nạp từng review lên Python thì 5.000 review mất hơn 10 giây
    label = ReviewAnalysis if action.aspect is None else ReviewAspect
    before, at = Review.created_at >= start - WINDOW, Review.created_at >= start
    counts = []
    for side in (~before, and_(before, ~at), at):  # history, before, after
        counts += [func.count().filter(side), func.count().filter(side, label.sentiment == "negative")]
    q = select(*counts).select_from(Review).join(label, label.review_id == Review.id).where(
        Review.store_id == action.store_id, Review.created_at >= start - WINDOW - HISTORY, Review.created_at < end, counted())
    if action.aspect is not None:
        q = q.where(ReviewAspect.aspect == action.aspect)
    hn, hneg, bn, bneg, an, aneg = db.execute(q).one()
    after_days = max(0, (vn_date(now) - action.day).days)  # mốc mới đặt thì "sau" mới có vài ngày
    enough = bn >= MIN_MENTIONS and an >= MIN_MENTIONS
    z = round(z_score(aneg, an, bneg, bn), 2) if enough else None
    final = z is not None and after_days >= WINDOW.days
    return {
        "before": {"mentions": bn, "negative": bneg},
        "after": {"mentions": an, "negative": aneg},
        "after_days": after_days,
        "enough": enough,
        # better: tỉ lệ chê giảm rõ | worse: tăng rõ | same: chưa thấy khác biệt chắc chắn | None: chưa đủ dữ liệu hoặc chưa đủ 28 ngày
        "verdict": None if not final else "better" if z <= -SIGNIFICANT_Z else "worse" if z >= SIGNIFICANT_Z else "same",
        "z": z,
        "spike_before": bn >= MIN_MENTIONS and hn >= 2 * MIN_MENTIONS and z_score(bneg, bn, hneg, hn) >= SIGNIFICANT_Z,
    }


def out(db: Session, a: StoreAction, now: datetime) -> dict:
    return {"id": a.id, "day": a.day.isoformat(), "aspect": a.aspect, "note": a.note, **impact(db, a, now)}


@router.get("")
def list_actions(store: Store = Depends(staff_store), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(StoreAction).where(StoreAction.store_id == store.id)
                      .order_by(StoreAction.day.desc(), StoreAction.id.desc()).limit(30)).all()
    return [out(db, a, now) for a in rows]


@router.post("", status_code=201)
def create_action(body: ActionIn, store: Store = Depends(manager_store), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    if body.aspect is not None and body.aspect not in ASPECT_VI:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không có khía cạnh này")
    if body.day > vn_date(now):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ngày áp dụng không được ở tương lai")
    action = StoreAction(store_id=store.id, day=body.day, aspect=body.aspect, note=body.note)
    db.add(action)
    db.commit()
    return out(db, action, now)


@router.delete("/{action_id}", status_code=204)
def delete_action(action_id: int, store: Store = Depends(manager_store), db: Session = Depends(get_db)):
    action = db.get(StoreAction, action_id)
    if not action or action.store_id != store.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy mốc này")
    db.delete(action)
    db.commit()
