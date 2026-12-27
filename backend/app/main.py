import logging
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from .migrate import migrate
from .routers import actions, auth, dashboard, google_import, insights, public, reviews, stores
from .security import PRODUCTION
from .services import nlp
from .services import weekly_report
from .services.analysis import analyze_pending


@asynccontextmanager
async def lifespan(app: FastAPI):
    migrate()  # Alembic upgrade head; đổi cấu trúc bảng thì thêm migration trong alembic/versions
    google_import.release_interrupted()
    nlp.load_model()  # nạp PhoBERT trước request đầu tiên (nếu đặt NLP_MODEL_DIR)
    threading.Thread(target=analyze_pending, daemon=True).start()  # chạy nền, không chặn server mở cổng
    threading.Thread(target=nlp.warm_up, daemon=True).start()
    weekly_report.start_scheduler()
    yield


app = FastAPI(
    title="Customer Feedback Analysis",
    lifespan=lifespan,
    # production không công khai tài liệu API
    docs_url=None if PRODUCTION else "/docs",
    redoc_url=None,
    openapi_url=None if PRODUCTION else "/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
for r in (auth, stores, reviews, public, dashboard, insights, actions, google_import):
    app.include_router(r.router)
app.include_router(public.demo)


@app.exception_handler(RequestValidationError)
def invalid_input(request: Request, exc: RequestValidationError):
    """Như mặc định của FastAPI nhưng không chép lại giá trị đã gửi: emoji bị cắt đôi không ghi được thành UTF-8 nên lỗi nhập liệu
    biến thành lỗi 500, và mật khẩu vừa gõ không nên nằm trong câu trả lời."""
    return JSONResponse({"detail": [{k: e[k] for k in ("type", "loc", "msg")} for e in exc.errors()]}, status_code=422)


@app.exception_handler(DataError)
@app.exception_handler(OverflowError)
def bad_value(request: Request, exc: Exception):
    """Giá trị đúng kiểu nhưng database không chứa nổi (id quá lớn, ký tự NUL, ngày ngoài khoảng): lỗi của người gửi, không phải 500."""
    logging.getLogger(__name__).warning("bad value at %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse({"detail": "Dữ liệu gửi lên không hợp lệ"}, status_code=422)


@app.get("/health")
def health():
    return {"status": "ok"}
