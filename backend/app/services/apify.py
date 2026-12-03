"""Lấy đánh giá Google Maps qua Apify (actor compass/Google-Maps-Reviews-Scraper).

Mỗi lần chạy tốn tiền thật nên mọi giới hạn nằm ở đây: số đánh giá, trần chi phí, và chỉ nhận link của đúng một địa điểm.
Ẩn danh: không lấy tên, ảnh, link người viết (personalData=False, chỉ tải các cột cần dùng).
"""

import os
import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

API = "https://api.apify.com/v2"
ACTOR = "compass~Google-Maps-Reviews-Scraper"
MAX_REVIEWS = 500
PRICE_PER_REVIEW = 0.0006  # USD mỗi đánh giá, gói Free của Apify
RUN_TIMEOUT_SECS = 900
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
TRANSPORT: httpx.BaseTransport | None = None  # test thay bằng httpx.MockTransport, không gọi mạng thật

_GOOGLE_HOST = re.compile(r"^(www\.|maps\.)?google\.[a-z]{2,3}(\.[a-z]{2})?$")
_SHORT_HOSTS = {"maps.app.goo.gl", "goo.gl"}
BAD_LINK = "Link chưa đúng. Mở trang của quán trên Google Maps rồi chép link, hoặc bấm Chia sẻ và sao chép đường liên kết."
NOT_PLACE = "Đây chưa phải link của một quán. Bấm vào quán trên Google Maps cho hiện trang của quán rồi chép lại link."


class ApifyError(Exception):
    """Lỗi có câu thông báo đọc được cho người dùng."""


def token() -> str | None:
    if value := os.getenv("APIFY_TOKEN", "").strip():
        return value
    # đọc thẳng file lúc dùng nên dán token xong không cần khởi động lại backend
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "APIFY_TOKEN":
                return value.strip().strip("\"'") or None
    return None


def _parts(url: str):
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError:
        raise ApifyError(BAD_LINK)
    if u.scheme not in ("http", "https") or port or u.username or u.password or not u.hostname:
        raise ApifyError(BAD_LINK)
    return u


def clean_url(raw: str) -> str:
    """Trả về link đầy đủ của một địa điểm. Link rút gọn được mở từng bước, chỉ đi tiếp nếu vẫn ở trong miền của Google."""
    url = raw.strip()
    for _ in range(5):
        u = _parts(url)
        host = u.hostname.lower()
        if _GOOGLE_HOST.match(host):
            # link tìm kiếm có thể trả về nhiều quán, cào hết là tốn tiền oan
            if not re.match(r"^/maps/place/[^/]+", u.path) or len(url) > 2000:
                raise ApifyError(NOT_PLACE)
            return u._replace(scheme="https").geturl()
        if host not in _SHORT_HOSTS or (host == "goo.gl" and not u.path.startswith("/maps")):
            raise ApifyError(BAD_LINK)
        try:
            with httpx.Client(timeout=10, transport=TRANSPORT) as client:
                res = client.get(u._replace(scheme="https").geturl())
        except httpx.HTTPError:
            raise ApifyError("Không mở được link rút gọn, hãy dán link đầy đủ của quán.")
        if not res.is_redirect:
            raise ApifyError(BAD_LINK)
        url = urljoin(url, res.headers["location"])
    raise ApifyError(BAD_LINK)


def _request(method: str, path: str, **kwargs):
    key = token()
    if not key:
        raise ApifyError("Chưa cấu hình APIFY_TOKEN trong file .env.")
    try:
        with httpx.Client(base_url=API, headers={"Authorization": f"Bearer {key}"}, timeout=30, transport=TRANSPORT) as client:
            res = client.request(method, path, **kwargs)
        if res.status_code == 401:
            raise ApifyError("APIFY_TOKEN không hợp lệ, hãy kiểm tra lại trong file .env.")
        if res.status_code in (402, 403):
            raise ApifyError("Tài khoản Apify đã hết hạn mức hoặc chưa được phép chạy actor này.")
        res.raise_for_status()
        return res.json()
    except (httpx.HTTPError, ValueError):
        raise ApifyError("Apify đang không phản hồi, thử lại sau ít phút.")


def start(url: str, max_reviews: int) -> dict:
    """Khởi chạy và trả về ngay (cào mất vài phút): {id, defaultDatasetId}."""
    # trần chi phí phòng actor đổi giá hoặc trả nhiều hơn số đã xin
    params = {"timeout": RUN_TIMEOUT_SECS, "maxTotalChargeUsd": round(max_reviews * PRICE_PER_REVIEW + 0.01, 2)}
    body = {"startUrls": [{"url": url}], "maxReviews": max_reviews, "reviewsSort": "newest", "language": "vi",
            "reviewsOrigin": "google", "personalData": False}
    return _request("POST", f"/acts/{ACTOR}/runs", params=params, json=body)["data"]


def run_status(run_id: str) -> str:
    return _request("GET", f"/actor-runs/{run_id}")["data"]["status"]


def reviews(dataset_id: str) -> list[dict]:
    params = {"clean": "true", "format": "json", "limit": MAX_REVIEWS, "fields": "title,placeId,text,stars,publishedAtDate,reviewId"}
    return _request("GET", f"/datasets/{dataset_id}/items", params=params)


def to_rows(items: list[dict]) -> list[dict]:
    """Đánh giá có chữ, theo đúng các cột của import file. Đánh giá chỉ chấm sao không có gì để phân tích nên bỏ."""
    return [{"content": i["text"], "rating": i.get("stars"), "created_at": i.get("publishedAtDate"), "source": "google",
             "external_id": i.get("reviewId")} for i in items if (i.get("text") or "").strip()]
