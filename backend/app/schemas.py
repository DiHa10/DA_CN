import re
import unicodedata
from datetime import date, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, field_serializer, field_validator, model_validator

from .labels import QUICK_TAG_BY_ID
from .timeutil import as_utc


_CONTROL_RE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def strip_control(value):
    """Gộp dấu tổ hợp thành chữ có dấu dựng sẵn (chữ chép từ web, macOS): "phở" gõ hai kiểu phải tìm ra nhau.
    Thay ký tự điều khiển (hay lẫn vào khi chép từ Word) bằng dấu cách: PostgreSQL không lưu được NUL, Excel không ghi được số còn lại."""
    return _CONTROL_RE.sub(" ", unicodedata.normalize("NFC", value)) if isinstance(value, str) else value


def normalize_phone(value: str | None) -> str | None:
    """Số Việt Nam dạng 0xxxxxxxxx; nhận cả +84 và dấu cách, chấm, gạch. Trống thì None."""
    if not value or not value.strip():
        return None
    digits = re.sub(r"[\s.\-()]", "", value)
    if digits.startswith("+84"):
        digits = "0" + digits[3:]
    if not re.fullmatch(r"0\d{9,10}", digits):
        raise ValueError("Số điện thoại chưa đúng, ví dụ 0912345678")
    return digits


def fits_bcrypt(password: str) -> str:
    """bcrypt chỉ đọc 72 byte đầu: dài hơn thì phần đuôi bị bỏ qua, gõ sai đuôi vẫn đăng nhập được."""
    if len(password.encode()) > 72:
        raise ValueError("Mật khẩu quá dài, hãy đặt tối đa 72 ký tự (chữ có dấu tính là 2 đến 3 ký tự)")
    return password


# chỉ dùng khi đặt mật khẩu mới; đăng nhập và "mật khẩu hiện tại" không kiểm tra để tài khoản cũ vẫn vào được
NewPassword = Annotated[str, Field(min_length=8, max_length=128), AfterValidator(fits_bcrypt)]


class UserCreate(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    password: NewPassword


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: NewPassword


class ForgotIn(BaseModel):
    email: str = Field(max_length=255)


class ResetIn(BaseModel):
    token: str = Field(max_length=1000)
    password: NewPassword


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class StoreIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    slug: str = Field(pattern=r"^[a-z0-9-]{3,100}$")


class StoreOut(StoreIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    report_email: str | None
    weekly_report: bool
    zalo_phone: str | None
    role: str  # vai trò của người đang xem


ROLE_PATTERN = r"^(owner|manager|staff)$"


class MemberOut(BaseModel):
    user_id: int
    email: str
    role: str


class MemberIn(BaseModel):
    email: str = Field(max_length=255)
    role: str = Field(pattern=ROLE_PATTERN)


class RoleIn(BaseModel):
    role: str = Field(pattern=ROLE_PATTERN)


class ReportSettings(BaseModel):
    report_email: str | None = Field(default=None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    weekly_report: bool


class ReplyIn(BaseModel):
    reply_text: str = Field(max_length=2000)  # chuỗi rỗng = xóa câu trả lời


class HiddenIn(BaseModel):
    hidden: bool


class StatusIn(BaseModel):
    status: str | None = Field(pattern=r"^(doing|done)$")  # None = chưa xử lý
    note: str | None = Field(default=None, max_length=500)

    _clean = field_validator("note")(strip_control)


class ActionIn(BaseModel):
    day: date = Field(ge=date(2000, 1, 1))  # ô ngày gõ dở cho ra năm 0002; ngày quá xa làm tính trước/sau bị tràn
    aspect: str | None = None  # None = tổng thể
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]


class ReplyDraft(BaseModel):
    reply_text: str


class InsightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    generated_at: datetime
    content: dict

    @field_serializer("generated_at")
    def _utc(self, v: datetime) -> datetime:
        return as_utc(v)


class PublicStore(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    slug: str
    zalo_phone: str | None


class ContactSettings(BaseModel):
    zalo_phone: str | None = Field(default=None, max_length=30)

    _phone = field_validator("zalo_phone")(normalize_phone)


class ReviewIn(BaseModel):
    content: str = Field(default="", max_length=2000)
    rating: int | None = Field(default=None, ge=1, le=5)
    author: str | None = Field(default=None, max_length=200)
    quick_tags: list[str] = Field(default_factory=list, max_length=6)

    _clean = field_validator("content", "author")(strip_control)

    @field_validator("quick_tags")
    @classmethod
    def _tags(cls, tags: list[str]) -> list[str]:
        if unknown := [t for t in tags if t not in QUICK_TAG_BY_ID]:
            raise ValueError(f"Không có lựa chọn {unknown[0]}")
        aspects = [QUICK_TAG_BY_ID[t][1] for t in tags]
        if len(set(aspects)) != len(aspects):
            raise ValueError("Mỗi khía cạnh chỉ chọn một ô")
        return tags

    @model_validator(mode="after")
    def _something_to_say(self):
        self.content = self.content.strip()
        if len(self.content) < 2 and not self.quick_tags:
            raise ValueError("Viết vài chữ góp ý hoặc chọn nhanh ít nhất một ô")
        return self


class PublicReviewIn(ReviewIn):
    device: str | None = Field(default=None, max_length=64)  # mã ngẫu nhiên trình duyệt tự giữ


class DemoIn(BaseModel):
    text: str = Field(min_length=2, max_length=300)


class AspectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    aspect: str
    sentiment: str
    corrected: bool = False


class AspectFix(BaseModel):
    sentiment: str = Field(pattern=r"^(positive|neutral|negative|none)$")  # none = câu không nhắc khía cạnh này


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    sentiment: str
    confidence: float


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source: str
    author: str | None
    content: str
    rating: int | None
    created_at: datetime
    reply_text: str | None
    replied_at: datetime | None
    spam_reasons: list[str] | None
    hidden: bool
    status: str | None
    status_note: str | None
    quick_tag_labels: list[str]
    analysis: AnalysisOut | None
    aspects: list[AspectOut]

    @field_serializer("created_at", "replied_at")
    def _utc(self, v: datetime | None) -> datetime | None:
        return as_utc(v) if v else None  # luôn kèm múi giờ để trình duyệt đổi đúng sang giờ địa phương
