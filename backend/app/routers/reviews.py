import csv
import io
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone

import pandas as pd
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import String, and_, cast, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..labels import ASPECT_VI, QUICK_TAGS, SENTIMENT_VI, SOURCE_VI, SPAM_VI, STATUS_VI
from ..models import AspectCorrection, Review, ReviewAnalysis, ReviewAspect, Store, User, utcnow
from ..ratelimit import SlidingWindow
from ..schemas import AspectFix, HiddenIn, ReplyDraft, ReplyIn, ReviewIn, ReviewOut, StatusIn, strip_control
from ..security import get_current_user, manager_store, staff_store
from ..services import reply, spam
from ..services.analysis import analyze_reviews, apply_corrections
from ..services.llm import LLMError
from ..timeutil import VN, vn_date, vn_day_start

router = APIRouter(prefix="/stores/{store_id}/reviews", tags=["reviews"])

MAX_IMPORT_ROWS = 10_000
MAX_IMPORT_BYTES = 5 * 1024 * 1024


def filtered_reviews(
    store: Store = Depends(staff_store),
    source: str | None = None,
    sentiment: str | None = None,
    aspect: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    replied: bool | None = None,
    spam: bool | None = None,
    hidden: bool | None = None,
    search: str | None = Query(None, alias="q", max_length=100),
    complaint: bool | None = None,
    status: str | None = Query(None, pattern=r"^(todo|doing|done|open)$"),
):
    """Bộ lọc dùng chung cho danh sách và file Excel, để file xuất ra khớp đúng những gì đang xem."""
    q = select(Review).where(Review.store_id == store.id)
    if source:
        q = q.where(Review.source == source)
    if aspect:
        mentions = select(ReviewAspect.review_id).where(ReviewAspect.aspect == aspect)
        if sentiment:  # có khía cạnh thì lọc cảm xúc của khía cạnh đó: "3 lượt chê phục vụ" phải ra đúng 3 review
            mentions = mentions.where(ReviewAspect.sentiment == sentiment)
        q = q.where(Review.id.in_(mentions))
    elif sentiment:
        q = q.join(ReviewAnalysis).where(ReviewAnalysis.sentiment == sentiment)
    if date_from:
        q = q.where(Review.created_at >= vn_day_start(date_from))
    if date_to:
        q = q.where(Review.created_at < vn_day_start(date_to + timedelta(days=1)))
    search = unicodedata.normalize("NFC", search or "").strip()
    if search:
        # tìm chữ trong nội dung và trong ô chọn nhanh (cụm từ bị chê ở Tổng quan dẫn sang đây); %, _ người dùng gõ là chữ thường, không phải ký tự đại diện
        term = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        tags = [t[0] for t in QUICK_TAGS if search.lower() in t[4]]
        q = q.where(or_(Review.content.ilike(f"%{term}%", escape="\\"),
                        *(cast(Review.quick_tags, String).contains(f'"{t}"', autoescape=True) for t in tags)))
    if complaint:  # review có lời chê: cả review tiêu cực hoặc có khía cạnh bị chê (như khối "Khách hay nhắc khi chê")
        q = q.where(or_(Review.id.in_(select(ReviewAnalysis.review_id).where(ReviewAnalysis.sentiment == "negative")),
                        Review.id.in_(select(ReviewAspect.review_id).where(ReviewAspect.sentiment == "negative"))))
    if spam is not None:
        q = q.where(Review.spam_reasons.is_not(None) if spam else Review.spam_reasons.is_(None))
    if hidden is not None:
        q = q.where(Review.hidden.is_(hidden))
    if status == "todo":
        q = q.where(Review.status.is_(None))
    elif status == "open":  # chưa xong: chưa xử lý hoặc đang xử lý
        q = q.where(or_(Review.status.is_(None), Review.status != "done"))
    elif status:
        q = q.where(Review.status == status)
    if replied is not None:
        q = q.where(Review.reply_text.is_not(None) if replied else Review.reply_text.is_(None))
    return q.order_by(Review.created_at.desc(), Review.id.desc())


@router.get("", response_model=list[ReviewOut])
def list_reviews(q=Depends(filtered_reviews), store: Store = Depends(staff_store), db: Session = Depends(get_db),
                 limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), before: int | None = None):
    """before: id của dòng cuối đang hiện, để tải tiếp. Dùng offset thì xử lý xong vài lời chê (rời bộ lọc "Chưa xong")
    là các dòng sau dồn lên và bị bỏ sót."""
    if before is not None:
        last = _owned_review(before, store, db)
        q = q.where(or_(Review.created_at < last.created_at, and_(Review.created_at == last.created_at, Review.id < last.id)))
    return db.scalars(q.limit(limit).offset(offset)).all()


@router.get("/export.xlsx")
def export_reviews(q=Depends(filtered_reviews), store: Store = Depends(manager_store),
                   db: Session = Depends(get_db)):
    rows = []
    for r in db.scalars(q):
        aspects = {a.aspect: SENTIMENT_VI[a.sentiment] for a in r.aspects}
        rows.append({
            "Ngày": vn_date(r.created_at).isoformat(),
            "Nguồn": SOURCE_VI.get(r.source, r.source),
            "Khách": _excel_safe(r.author or ""),
            "Số sao": r.rating,
            "Nội dung": _excel_safe(r.content),
            "Chọn nhanh": _excel_safe(", ".join(r.quick_tag_labels)),
            "Cảm xúc": SENTIMENT_VI[r.analysis.sentiment] if r.analysis else "Chưa phân tích",
            **{label: aspects.get(key, "") for key, label in ASPECT_VI.items()},
            "Nghi spam": ", ".join(SPAM_VI.get(x, x) for x in r.spam_reasons or []),
            "Ẩn khỏi thống kê": "Có" if r.hidden else "",
            "Xử lý": STATUS_VI.get(r.status, ""),
            "Ghi chú xử lý": _excel_safe(r.status_note or ""),
        })
    columns = ["Ngày", "Nguồn", "Khách", "Số sao", "Nội dung", "Chọn nhanh", "Cảm xúc", *ASPECT_VI.values(), "Nghi spam", "Ẩn khỏi thống kê",
               "Xử lý", "Ghi chú xử lý"]
    buf = io.BytesIO()
    pd.DataFrame(rows, columns=columns).to_excel(buf, index=False, sheet_name="Đánh giá")
    filename = f"danh-gia-{store.slug}-{vn_date(utcnow()).isoformat()}.xlsx"
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("", response_model=ReviewOut, status_code=201)
def create_review(body: ReviewIn, tasks: BackgroundTasks, store: Store = Depends(manager_store),
                  db: Session = Depends(get_db)):
    review = Review(store_id=store.id, source="manual", **body.model_dump())
    db.add(review)
    db.commit()
    tasks.add_task(analyze_reviews, [review.id])
    return review


@router.post("/import", status_code=201)
def import_reviews(file: UploadFile, tasks: BackgroundTasks, store: Store = Depends(manager_store),
                   db: Session = Depends(get_db)):
    """Nhận CSV/XLSX có cột bắt buộc `content`; cột tùy chọn: rating, author, source, created_at, external_id."""
    raw = file.file.read(MAX_IMPORT_BYTES + 1)
    if len(raw) > MAX_IMPORT_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "File tối đa 5MB")
    try:
        # giữ nguyên chữ trong ô: để pandas tự đoán kiểu thì cột số có một ô trống biến 123 thành 123.0, mã đánh giá không còn khớp lần nhập trước
        if (file.filename or "").lower().endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(raw), dtype=object)
        else:
            header = raw.split(b"\n", 1)[0]
            # Excel trên Windows đặt vùng Việt Nam lưu CSV bằng dấu chấm phẩy
            sep = ";" if b";" in header and b"," not in header else ","
            _check_columns(raw.decode("utf-8-sig"), sep)
            # index_col=False: dòng nào cũng dư dấu phẩy ở cuối thì pandas lấy cột nội dung làm chỉ mục, số sao thành nội dung
            df = pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig", dtype=str, sep=sep, index_col=False)
    except HTTPException:
        raise
    except Exception:
        if raw.startswith(b"\xd0\xcf\x11\xe0"):  # Excel 97-2003, pandas cần thêm thư viện xlrd mới đọc được
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Chưa hỗ trợ file .xls đời cũ: mở bằng Excel rồi lưu lại thành .xlsx")
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không đọc được file: dùng .xlsx, hoặc CSV lưu kiểu UTF-8")
    df.columns = [str(c).strip().lower() for c in df.columns]
    if "content" not in df.columns:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File thiếu cột 'content'")
    if len(df) > MAX_IMPORT_ROWS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Tối đa {MAX_IMPORT_ROWS} dòng mỗi lần")

    ids, skipped, bad_dates = import_rows(db, store, df.to_dict("records"))
    tasks.add_task(analyze_reviews, ids)
    return {"imported": len(ids), "skipped": skipped, **({"bad_dates": bad_dates} if bad_dates else {})}


def _check_columns(text: str, sep: str) -> None:
    """Lời khách có dấu phẩy mà không đặt trong ngoặc kép thì bị cắt thành nhiều ô: báo đúng dòng, không nhập nửa câu."""
    reader = csv.reader(io.StringIO(text), delimiter=sep)
    width = len(next(reader, []))
    for row in reader:
        if any(cell.strip() for cell in row[width:]):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Dòng {reader.line_num} có nhiều ô hơn dòng tiêu đề. "
                                f'Nội dung có dấu "{sep}" phải đặt trong ngoặc kép, hoặc lưu file thành .xlsx')


# số sao từ 1 tới 5, cả khi file ghi kiểu "4,0", "5 sao", "3/5", "2 ★"
_STARS = re.compile(r"([1-4](?:[.,]\d+)?|5(?:[.,]0+)?)\s*(?:/\s*5|sao|stars?|[★⭐*]\ufe0f?)?", re.IGNORECASE)


def import_rows(db: Session, store: Store, rows: list[dict]) -> tuple[list[int], int, int]:
    """Lưu các dòng đánh giá (từ file hoặc Apify), bỏ dòng trống và dòng trùng external_id.
    Trả về (id đã lưu, số dòng bỏ qua, số dòng có ngày không đọc được nên tính là hôm nay)."""
    existing = set(db.scalars(select(Review.external_id).where(
        Review.store_id == store.id, Review.external_id.is_not(None))).all())
    reviews, skipped, bad_dates = [], 0, 0
    for row in rows:
        content = str(_clean(row.get("content")) or "").strip()[:2000]  # ô trống pandas đọc thành NaN, str ra "nan"
        ext = _clean(row.get("external_id"))
        ext = str(ext).strip()[:200] if ext is not None else None  # ô chỉ có dấu cách là không có mã, không phải mã trùng nhau
        if len(content) < 2 or (ext and ext in existing):
            skipped += 1
            continue
        rating = _STARS.fullmatch(str(_clean(row.get("rating"))).strip())
        created = _parse_time(_clean(row.get("created_at")))
        author = _clean(row.get("author"))
        if ext:
            existing.add(ext)
        if created is None and str(_clean(row.get("created_at")) or "").strip():
            bad_dates += 1
        reviews.append(Review(
            store_id=store.id, content=content, external_id=ext or None,
            source=_source(_clean(row.get("source"))),
            rating=int(rating[1][0]) if rating else None,
            author=str(author)[:200] if author is not None else None,
            created_at=created or datetime.now(timezone.utc),
        ))
    db.add_all(reviews)
    try:
        db.commit()
    except IntegrityError:  # hai lần nhập cùng file chạy song song: lần kia vừa lưu các mã này
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Có lần nhập khác vừa lưu các đánh giá này, hãy thử lại")
    return [r.id for r in reviews], skipped, bad_dates


# mỗi gợi ý chiếm GPU vài giây
draft_limit = SlidingWindow(60, 3600, "Đã gợi ý quá nhiều câu trả lời trong giờ này, thử lại sau")


def _owned_review(review_id: int, store: Store, db: Session, lock: bool = False) -> Review:
    """lock: giữ dòng này tới khi commit, người khác sửa cùng đánh giá phải đợi (SQLite bỏ qua)."""
    review = db.get(Review, review_id, with_for_update=lock or None)
    if not review or review.store_id != store.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy đánh giá")
    return review


@router.post("/{review_id}/reply-draft", response_model=ReplyDraft)
def reply_draft(review_id: int, store: Store = Depends(staff_store), db: Session = Depends(get_db)):
    review = _owned_review(review_id, store, db)
    draft_limit.check(str(store.id))  # chỉ tính lượt khi AI trả kết quả thành công
    db.commit()  # trả kết nối DB về pool trước khi chờ AI (vài giây tới cả phút)
    try:
        text = reply.draft(store, review)
        draft_limit.hit(str(store.id))
        return ReplyDraft(reply_text=text)
    except LLMError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))


@router.put("/{review_id}/reply", response_model=ReviewOut)
def save_reply(review_id: int, body: ReplyIn, store: Store = Depends(staff_store), db: Session = Depends(get_db)):
    review = _owned_review(review_id, store, db)
    text = body.reply_text.strip()
    review.reply_text, review.replied_at = (text, utcnow()) if text else (None, None)
    db.commit()
    return review


@router.put("/{review_id}/status", response_model=ReviewOut)
def set_status(review_id: int, body: StatusIn, store: Store = Depends(staff_store), db: Session = Depends(get_db)):
    """Theo dõi đã xử lý lời chê chưa (gọi lại khách, đổi món...). Nhân viên trực tiếp xử lý nên ai cũng cập nhật được."""
    review = _owned_review(review_id, store, db)
    note = (body.note or "").strip()
    review.status, review.status_note, review.status_at = body.status, note or None, utcnow()
    db.commit()
    return review


@router.put("/{review_id}/aspects/{aspect}", response_model=ReviewOut)
def fix_aspect(review_id: int, aspect: str, body: AspectFix, store: Store = Depends(manager_store),
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Sửa nhãn model đoán sai cho một khía cạnh; sửa về đúng nhãn của model thì coi như bỏ lần sửa."""
    if aspect not in ASPECT_VI:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không có khía cạnh này")
    review = _owned_review(review_id, store, db, lock=True)  # hai người sửa cùng lúc: cả hai cùng thêm một lần sửa thì lỗi 500
    if not review.analysis:
        raise HTTPException(status.HTTP_409_CONFLICT, "Đánh giá đang được phân tích, thử lại sau ít giây")
    fix = next((c for c in review.corrections if c.aspect == aspect), None)
    model_label = fix.model_label if fix else next((a.sentiment for a in review.aspects if a.aspect == aspect), "none")
    if body.sentiment == model_label:
        if fix:
            review.corrections.remove(fix)
    elif fix:
        fix.human_label, fix.user_id, fix.created_at = body.sentiment, user.id, utcnow()
    else:
        review.corrections.append(AspectCorrection(aspect=aspect, model_label=model_label, human_label=body.sentiment, user_id=user.id))
    if fix and body.sentiment == model_label:
        # bỏ lần sửa: lấy lại nhãn model cho khía cạnh này trước khi áp các lần sửa còn lại
        review.aspects = [a for a in review.aspects if a.aspect != aspect]
        if model_label != "none":
            review.aspects.append(ReviewAspect(aspect=aspect, sentiment=model_label))
    apply_corrections(review)
    spam.flag_reviews(db, [review])  # cảm xúc đổi thì luật "số sao ngược nội dung" phải xét lại
    db.commit()
    db.refresh(review)
    return review


@router.put("/{review_id}/hidden", response_model=ReviewOut)
def set_hidden(review_id: int, body: HiddenIn, store: Store = Depends(manager_store), db: Session = Depends(get_db)):
    """Ẩn review (thường là spam) khỏi thống kê, tóm tắt AI và báo cáo; review vẫn còn để xem lại hoặc bỏ ẩn."""
    review = _owned_review(review_id, store, db)
    if body.hidden and not review.spam_reasons:  # ẩn tùy ý thì giấu được lời chê thật khỏi báo cáo
        raise HTTPException(400, "Chỉ ẩn được đánh giá bị nghi spam")
    review.hidden = body.hidden
    db.commit()
    return review


def _excel_safe(text: str) -> str:
    text = strip_control(text)  # dữ liệu lưu từ trước khi có bước lọc lúc nhận
    # nội dung do khách gõ: chuỗi mở đầu bằng = + - @ sẽ thành công thức khi mở bằng Excel
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _source(value) -> str:
    """Mã nguồn ("google") hoặc tên hiện trong file Excel xuất ra ("Google Maps"). Nguồn lạ tính là nhập từ file:
    biểu đồ "Góp ý đến từ đâu" và bộ lọc Nguồn chỉ biết bốn nguồn này, để nguyên thì review biến mất khỏi đó."""
    text = str(value or "").strip().lower()
    return next((key for key, label in SOURCE_VI.items() if text in (key, label.lower())), "csv")


def _parse_time(value) -> datetime | None:
    """Ngày giờ trong file nhập. File do quán tự làm ghi kiểu Việt Nam: ngày trước tháng ("07/11/2026" là 7/11),
    giờ không kèm múi giờ là giờ Việt Nam. Chuỗi có múi giờ (Apify: "2026-11-07T05:00:00Z") giữ nguyên."""
    if value is None:
        return None
    if isinstance(value, datetime):  # ô ngày của Excel: pandas đọc sẵn thành datetime, không có múi giờ
        t = pd.Timestamp(value)
    else:
        text = str(value).strip()
        # ISO (năm trước) không được đọc theo kiểu ngày trước: "2026-11-07" vẫn là 7/11
        t = pd.to_datetime(text, errors="coerce", dayfirst=not re.match(r"\d{4}-", text))
    if pd.isna(t):
        return None
    if t.tzinfo is None:
        t = t.tz_localize(VN)
    t = t.tz_convert(timezone.utc).to_pydatetime()
    # gõ nhầm năm thành tương lai: coi như không có ngày, nếu không review nằm mãi trong "7 ngày qua" và đầu danh sách
    return t if t <= datetime.now(timezone.utc) + timedelta(days=1) else None


def _clean(value):
    return None if value is None or (isinstance(value, float) and pd.isna(value)) else strip_control(value)
