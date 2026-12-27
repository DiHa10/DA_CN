"""Nhập đánh giá bằng link Google Maps: khởi chạy Apify, chờ xong, cho người dùng xác nhận đúng quán rồi mới lưu.

Trạng thái job nằm trong DB và được cập nhật mỗi lần giao diện hỏi, nên rời trang hay khởi động lại backend vẫn không mất kết quả.
running -> ready -> importing -> imported; lỗi thì failed.
"""

from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..db import SessionLocal, get_db
from ..models import ScrapeJob, Store, utcnow
from ..ratelimit import SlidingWindow
from ..security import manager_store
from ..services import apify
from ..services.analysis import analyze_reviews
from ..timeutil import as_utc
from .reviews import import_rows

router = APIRouter(prefix="/stores/{store_id}/google-import", tags=["google-import"])

per_store = SlidingWindow(10, 3600, "Đã lấy đánh giá nhiều lần trong giờ này, thử lại sau")
STUCK_AFTER = timedelta(seconds=apify.RUN_TIMEOUT_SECS + 300)  # Apify đã tự dừng từ trước: không để quán bị khóa mãi


class GoogleImportIn(BaseModel):
    url: str = Field(min_length=10, max_length=2000)
    max_reviews: int = Field(default=200, ge=1, le=apify.MAX_REVIEWS)


def release_interrupted() -> None:
    """Backend tắt giữa lúc nhập thì job kẹt ở importing: đưa về ready để bấm Nhập lại (dòng đã lưu được bỏ qua theo external_id).
    shortcut: chỉ đúng khi chạy một tiến trình backend; chạy nhiều worker thì phải phân biệt job của worker còn sống."""
    with SessionLocal() as db:
        db.execute(update(ScrapeJob).where(ScrapeJob.status == "importing").values(status="ready"))
        db.commit()


def _out(job: ScrapeJob) -> dict:
    return {"id": job.id, "status": job.status, "url": job.url, "max_reviews": job.max_reviews, "place_name": job.place_name,
            "found": job.found, "imported": job.imported, "skipped": job.skipped, "error": job.error}


def _fail(job: ScrapeJob, message: str) -> None:
    job.status, job.error, job.finished_at = "failed", message, utcnow()


def _finish(job: ScrapeJob, items: list[dict]) -> None:
    rows = apify.to_rows(items)
    if len({i["placeId"] for i in items if i.get("placeId")}) > 1:
        _fail(job, "Link này trả về nhiều địa điểm. Hãy mở đúng trang của một quán rồi chép lại link.")
    elif not rows:
        _fail(job, "Không tìm thấy đánh giá có nội dung ở địa điểm này.")
    else:
        job.status, job.found, job.finished_at = "ready", len(rows), utcnow()
        job.place_name = next((str(i["title"])[:300] for i in items if i.get("title")), None)


def _sync(db: Session, job: ScrapeJob) -> ScrapeJob:
    """Hỏi Apify nếu job còn chạy. Lỗi mạng tạm thời thì để lần hỏi sau thử lại."""
    if job.status != "running":
        return job
    try:
        state = apify.run_status(job.run_id)
        items = apify.reviews(job.dataset_id) if state == "SUCCEEDED" else []
    except apify.ApifyError:
        state, items = None, []
    # trong lúc chờ Apify, lần hỏi khác có thể đã xong và người dùng đã bấm Nhập: ghi đè thì job quay về "ready"
    current = db.get(ScrapeJob, job.id, populate_existing=True, with_for_update=True)
    if not current or current.status != "running":
        db.commit()
        return job
    if state == "SUCCEEDED":
        _finish(job, items)
    elif state in ("FAILED", "ABORTED", "TIMED-OUT"):
        _fail(job, "Apify không lấy được đánh giá của địa điểm này, thử lại sau.")
    if job.status == "running" and utcnow() - as_utc(job.created_at) > STUCK_AFTER:
        _fail(job, "Lấy đánh giá quá lâu nên đã dừng, thử lại sau.")
    db.commit()
    return job


def _latest(db: Session, store: Store) -> ScrapeJob | None:
    return db.scalar(select(ScrapeJob).where(ScrapeJob.store_id == store.id).order_by(ScrapeJob.id.desc()).limit(1))


def _job(db: Session, store: Store, job_id: int) -> ScrapeJob:
    job = db.get(ScrapeJob, job_id)
    if not job or job.store_id != store.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy lần lấy đánh giá này")
    return job


@router.get("")
def latest(store: Store = Depends(manager_store), db: Session = Depends(get_db)):
    job = _latest(db, store)
    return {"configured": bool(apify.token()), "job": _out(_sync(db, job)) if job else None}


@router.post("", status_code=201)
def start(body: GoogleImportIn, store: Store = Depends(manager_store), db: Session = Depends(get_db)):
    if not apify.token():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Chưa cấu hình APIFY_TOKEN trong file .env.")
    current = _latest(db, store)
    if current and _sync(db, current).status == "running":
        raise HTTPException(status.HTTP_409_CONFLICT, "Quán này đang lấy đánh giá, đợi xong rồi lấy tiếp")
    try:
        url = apify.clean_url(body.url)
    except apify.ApifyError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    # giữ dòng của quán tới khi lưu xong job: hai người cùng bấm thì người sau phải đợi rồi thấy job vừa tạo, không trả tiền Apify hai lần.
    # key_share: khách vẫn gửi góp ý được trong lúc chờ (thêm review cần khóa nhẹ trên dòng quán). SQLite bỏ qua khóa.
    db.execute(select(Store.id).where(Store.id == store.id).with_for_update(key_share=True))
    current = _latest(db, store)
    if current and current.status == "running":
        raise HTTPException(status.HTTP_409_CONFLICT, "Quán này đang lấy đánh giá, đợi xong rồi lấy tiếp")
    per_store.hit(str(store.id))  # đặt sau bước kiểm tra link: dán sai link không mất lượt
    try:
        run = apify.start(url, body.max_reviews)
    except apify.ApifyError as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(e))
    job = ScrapeJob(store_id=store.id, url=url, max_reviews=body.max_reviews, run_id=run["id"], dataset_id=run["defaultDatasetId"])
    db.add(job)
    db.commit()
    return _out(job)


@router.get("/{job_id}")
def check(job_id: int, store: Store = Depends(manager_store), db: Session = Depends(get_db)):
    return _out(_sync(db, _job(db, store, job_id)))


@router.post("/{job_id}/confirm")
def confirm(job_id: int, tasks: BackgroundTasks, store: Store = Depends(manager_store), db: Session = Depends(get_db)):
    job = _job(db, store, job_id)
    # đổi trạng thái trong một câu lệnh: bấm Nhập hai lần thì lần sau không làm gì
    claimed = db.execute(update(ScrapeJob).where(ScrapeJob.id == job.id, ScrapeJob.status == "ready").values(status="importing")).rowcount
    db.commit()
    if not claimed:
        raise HTTPException(status.HTTP_409_CONFLICT, "Lần lấy đánh giá này đã được nhập hoặc chưa xong")
    db.refresh(job)
    try:
        ids, job.skipped = import_rows(db, store, apify.to_rows(apify.reviews(job.dataset_id)))
    except Exception as e:
        db.rollback()
        job.status = "ready"
        db.commit()
        if isinstance(e, apify.ApifyError):
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(e))
        raise
    job.status, job.imported = "imported", len(ids)
    db.commit()
    tasks.add_task(analyze_reviews, ids)
    return _out(job)


@router.delete("/{job_id}", status_code=204)
def discard(job_id: int, store: Store = Depends(manager_store), db: Session = Depends(get_db)):
    job = _job(db, store, job_id)
    if job.status in ("running", "importing"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Đang xử lý, đợi xong rồi bỏ qua")
    db.delete(job)
    db.commit()
    return Response(status_code=204)
