"""Dữ liệu demo: tài khoản demo + 3 chi nhánh "Phở Ngon", mỗi quán một câu chuyện để trình bày một nhóm tính năng.

- Quận 1: phục vụ bị chê kéo dài, nhất là giờ trưa (bản đồ giờ). 40 ngày trước quán thêm người ca trưa -> mốc cải thiện
  đã đủ 28 ngày, có kết luận. Mốc giảm giá 10 ngày trước -> chưa kết luận. Nhiều lời chê đã xử lý, nhiều review đã trả lời.
- Thủ Đức: 5 ngày trước đổi nhà cung cấp thịt bò, từ đó món ăn bị chê dồn dập -> cảnh báo bất thường;
  một khách gửi 3 lần cùng một câu qua QR -> nghi spam.
- Bình Thạnh: quán nhỏ, ít review -> trang So sánh làm mờ khía cạnh ít lượt nhắc.

Chạy: .venv/Scripts/python seed.py           tạo các quán mẫu còn thiếu
      .venv/Scripts/python seed.py --reset   xóa 3 quán mẫu rồi tạo lại (không đụng quán khác)
Tài khoản: demo@example.test. Mật khẩu và số quản lý đọc từ DEMO_PASSWORD, DEMO_PHONE trong .env; thiếu mật khẩu thì
tài khoản mới nhận mật khẩu ngẫu nhiên in ra màn hình, thiếu số thì form góp ý không hiện khung liên hệ. Cần NLP_MODEL_DIR như khi chạy backend để phân tích bằng PhoBERT.
"""

import os
import random
import secrets
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import select

from app.db import SessionLocal
from app.migrate import migrate
from app.models import Review, Store, StoreAction, StoreMember, User
from app.schemas import normalize_phone
from app.security import hash_password, verify_password
from app.services.analysis import analyze_reviews
from app.services.spam import is_near_duplicate
from app.timeutil import VN, vn_date

EMAIL = "demo@example.test"
DAYS = 130  # đủ cho mốc 40 ngày trước: 28 ngày trước mốc + 8 tuần nền

# (khen, chê): câu ngắn model đã đọc đúng. Model đọc sai "thịt bò dai" (khen), "nước dùng nguội" (trung lập),
# "trà đá có mùi lạ" (khen), "nhà vệ sinh dơ" (khen) nên không dùng ở đây; xem báo cáo hạn chế của model.
PARTS = {
    "food": (["phở rất ngon", "nước dùng đậm đà", "thịt bò mềm"],
             ["phở hơi nhạt", "rau không tươi", "thịt bò bị hôi", "nước dùng nhạt nhẽo", "phở không ngon như trước", "bánh phở bị bở"]),
    "drinks": (["nước uống ngon"], ["trà đá dở"]),
    "service": (["nhân viên thân thiện", "phục vụ nhanh", "chủ quán nhiệt tình"],
                ["phục vụ chậm", "đợi lâu quá", "nhân viên thái độ khó chịu", "gọi món mãi không thấy ai", "nhân viên lơ là khách"]),
    "price": (["giá hợp lý", "giá rẻ so với chất lượng"], ["giá hơi cao", "đắt so với lượng thịt"]),
    "ambience": (["quán sạch sẽ", "không gian thoáng mát"], ["quán hơi ồn", "bàn ghế bẩn", "chỗ ngồi chật chội", "quán nóng nực"]),
    "location": (["dễ tìm"], ["đường vào quán khó tìm", "chỗ gửi xe xa"]),
}
WEIGHTS = {"food": 0.9, "drinks": 0.25, "service": 0.6, "price": 0.4, "ambience": 0.35, "location": 0.15}
# mở đầu chỉ có lúc nào, đi với ai (không chứa từ của khía cạnh nào): để các câu ghép từ mẫu không trùng nhau
# rồi bị luật chống spam gắn cờ nhầm
WHEN = ["Sáng thứ Bảy", "Trưa nay", "Tối qua", "Hôm trước", "Chủ nhật vừa rồi", "Lần đầu ghé", "Sáng nay"]
WHO = ["đi một mình", "đi với bạn", "đi cùng gia đình", "đi với đồng nghiệp", "dẫn con đi ăn"]
HOURS = [6] * 4 + [7] * 5 + [8] * 3 + [9] + [11] * 4 + [12] * 5 + [13] * 3 + [17] * 2 + [18] * 3 + [19] * 3 + [20] * 2 + [21]
NOTES = ["Đã gọi điện xin lỗi khách", "Đã nhắc ca trưa", "Tặng khách phiếu giảm giá lần sau", "Đã đổi nhà cung cấp rau"]
REPLIES = ("Cảm ơn bạn đã ghé quán và góp ý, hẹn gặp lại bạn!",
           "Quán xin lỗi vì trải nghiệm chưa tốt, quán đã nhắc nhân viên và mong bạn cho quán cơ hội phục vụ lại.")


def q1_rate(aspect: str, ago: int, hour: int) -> float:
    if aspect == "service":  # trước mốc thêm người: giờ trưa quá tải
        return (0.85 if 11 <= hour < 14 else 0.2) if ago > 40 else (0.15 if 11 <= hour < 14 else 0.1)
    if aspect == "price":
        return 0.3 if ago > 10 else 0.15
    return {"food": 0.1, "drinks": 0.15, "ambience": 0.15, "location": 0.25}[aspect]


def td_rate(aspect: str, ago: int, hour: int) -> float:
    if aspect == "food":
        return 0.8 if ago <= 4 else 0.12  # đổi nhà cung cấp thịt 5 ngày trước
    return {"drinks": 0.2, "service": 0.25, "price": 0.25, "ambience": 0.3, "location": 0.2}[aspect]


def bt_rate(aspect: str, ago: int, hour: int) -> float:
    return {"food": 0.2, "drinks": 0.2, "service": 0.2, "price": 0.1, "ambience": 0.45, "location": 0.4}[aspect]


STORES = [  # (slug, tên, tỉ lệ chê, số review mỗi ngày (theo số ngày trước hôm nay), các mốc (ngày trước, khía cạnh, ghi chú))
    ("pho-ngon-q1", "Phở Ngon Quận 1", q1_rate, lambda ago: 3.5,
     [(40, "service", "Thêm 1 nhân viên ca trưa (11h–13h)"), (10, "price", "Giảm 5.000đ tô đặc biệt")]),
    ("pho-ngon-thu-duc", "Phở Ngon Thủ Đức", td_rate, lambda ago: 4 if ago <= 4 else 2,
     [(5, "food", "Đổi nhà cung cấp thịt bò")]),
    ("pho-ngon-binh-thanh", "Phở Ngon Bình Thạnh", bt_rate, lambda ago: 0.6, []),
]


def at(day: date, hour: int, minute: int, now: datetime) -> datetime:
    t = datetime.combine(day, time(hour, minute), VN).astimezone(timezone.utc)
    return min(t, now - timedelta(minutes=5))  # review hôm nay không nằm ở tương lai


def make_reviews(rng: random.Random, store: Store, rate, per_day, now: datetime) -> list[Review]:
    today, out = vn_date(now), []
    for ago in range(DAYS, -1, -1):
        for _ in range(int(per_day(ago)) + (rng.random() < per_day(ago) % 1)):
            hour = rng.choice(HOURS)
            aspects = [a for a in WEIGHTS if rng.random() < WEIGHTS[a]][:3] or ["food"]
            bad = [rng.random() < rate(a, ago, hour) for a in aspects]
            created = at(today - timedelta(days=ago), hour, rng.randrange(60), now)
            recent = [r.content for r in out[-300:] if r.created_at > created - timedelta(days=8)]  # cửa sổ ±7 ngày của luật trùng lặp
            for _ in range(100):  # câu ghép từ mẫu dễ trùng nhau; khách thật thì không, nên chọn lại cho khỏi bị gắn cờ spam
                opener = "" if rng.random() < 0.15 else f"{rng.choice(WHEN)} {rng.choice(WHO)}, "
                text = opener + ", ".join(rng.choice(PARTS[a][b]) for a, b in zip(aspects, bad))
                text = text[0].upper() + text[1:] + "."
                if not any(is_near_duplicate(text, c) for c in recent):
                    break
            else:  # mọi cách ghép đều gần trùng: chỉ giữ ý đầu, câu dưới 8 từ thì luật trùng lặp không xét
                aspects, bad = aspects[:1], bad[:1]
                text = rng.choice(PARTS[aspects[0]][bad[0]]).capitalize() + "."
            share = 1 - sum(bad) / len(bad)
            rating = max(1, min(5, round(1 + 4 * share + rng.uniform(-0.6, 0.6))))
            source = rng.choices(["google", "qr", "csv", "manual"], [45, 40, 10, 5])[0]
            r = Review(store_id=store.id, source=source, content=text,
                       rating=rating, created_at=created,
                       external_id=f"seed-{store.slug}-{len(out)}" if source in ("google", "csv") else None)
            if any(bad) and ago > 2 and rng.random() < 0.85:  # phần lớn lời chê cũ đã được xử lý
                r.status, r.status_note = rng.choice([("done", rng.choice(NOTES)), ("done", None), ("doing", None)])
                r.status_at = r.created_at + timedelta(hours=rng.randint(2, 30))
            if source == "google" and ago > 2 and rng.random() < 0.35:
                r.reply_text, r.replied_at = REPLIES[any(bad)], r.created_at + timedelta(hours=rng.randint(3, 48))
            out.append(r)
    return out


def main(reset: bool):
    migrate()
    rng = random.Random(42)
    now = datetime.now(timezone.utc)
    phone, password = normalize_phone(os.getenv("DEMO_PHONE")), os.getenv("DEMO_PASSWORD")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == EMAIL))
        if not user:
            if not password:
                password = secrets.token_urlsafe(12)
                print(f"Mật khẩu của {EMAIL}: {password}")
            user = User(email=EMAIL, password_hash=hash_password(password))
            db.add(user)
            db.flush()
        elif password and not verify_password(password, user.password_hash):  # đổi DEMO_PASSWORD rồi chạy lại là đổi mật khẩu
            user.password_hash = hash_password(password)
        ids = []
        for slug, name, rate, per_day, actions in STORES:
            old = db.scalar(select(Store).where(Store.slug == slug))
            if old and not reset:
                print(f"Đã có {name}, bỏ qua (thêm --reset để tạo lại).")
                continue
            if old:
                if not any(m.user_id == user.id and m.role == "owner" for m in old.members):
                    sys.exit(f"Quán {slug} không phải của {EMAIL}, không xóa.")
                db.delete(old)
                db.flush()
            store = Store(name=name, slug=slug, zalo_phone=phone,
                          members=[StoreMember(user_id=user.id, role="owner")])
            db.add(store)
            db.flush()
            reviews = make_reviews(rng, store, rate, per_day, now)
            if slug == "pho-ngon-thu-duc":  # một khách gửi lại cùng một câu 3 lần qua QR
                spam = "Phở hôm nay dở tệ, thịt bò dai nhách, nước dùng nhạt thếch, không bao giờ quay lại nữa."
                t = at(vn_date(now) - timedelta(days=2), 19, 5, now)
                reviews += [Review(store_id=store.id, source="qr", content=spam, rating=1, client_hash="seed-spam",
                                   created_at=t + timedelta(minutes=3 * i)) for i in range(3)]
            db.add_all(reviews)
            db.add_all(StoreAction(store_id=store.id, day=vn_date(now) - timedelta(days=ago), aspect=aspect, note=note)
                       for ago, aspect, note in actions)
            db.flush()
            ids += [r.id for r in reviews]
            print(f"{name}: {len(reviews)} review, {len(actions)} mốc")
        db.commit()
    print("Đang phân tích…")
    analyze_reviews(ids)
    print(f"Xong. Đăng nhập {EMAIL}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252, không in được tiếng Việt
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    main("--reset" in sys.argv)
