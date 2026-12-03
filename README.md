# Hệ thống tự động đánh giá và phân tích phản hồi khách hàng

**Quán Nghe**: web giúp chủ quán ăn gom góp ý của khách, tự phân tích khen/chê theo từng khía cạnh và gợi ý điều cần cải thiện.

- `backend/`: FastAPI + SQLAlchemy, phân tích cảm xúc và ABSA (`app/services/nlp.py`)
- `frontend/`: Next.js
- `ml/`: train và đánh giá model ABSA (từ điển / TF-IDF / PhoBERT) trên VLSP 2018 nhà hàng

## Chạy bằng Docker (một lệnh, nên dùng)
Chỉ cần cài [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows: bật WSL2 khi được hỏi). Không cần Python, Node, PostgreSQL hay Ollama.

1. (Tùy chọn) Đặt model PhoBERT đã train vào `ml/models/absa/` (518 MB, không có trong git, xin nhóm qua Drive). Không có thì hệ thống tự dùng bộ từ điển, độ chính xác thấp hơn.
2. Chép `.env.example` thành `.env` và đặt `SECRET_KEY` (bắt buộc, lệnh tạo khóa có trong file). Gmail thì tùy chọn.
3. Chạy tại thư mục repo:
```bash
docker compose up -d --build
```
Lần đầu mất 10–20 phút (tải image, cài thư viện, tải model Qwen ~2 GB). Xong thì mở http://localhost:3000 và bấm Đăng ký.

Tạo sẵn tài khoản và dữ liệu demo (`demo@example.test`, mật khẩu là `DEMO_PASSWORD` trong `.env`):
```bash
docker compose exec backend python seed.py
```
Dữ liệu demo là 3 chi nhánh "Phở Ngon" (khoảng 800 review trong 130 ngày), mỗi quán dựng sẵn một tình huống: Quận 1 có mốc cải thiện đã có kết luận và lời chê dồn vào giờ trưa, Thủ Đức đang có cảnh báo món ăn và 3 góp ý nghi spam, Bình Thạnh ít review. Các mốc thời gian tính từ ngày chạy, nên **chạy lại `seed.py --reset` vào sáng ngày demo** để cảnh báo "5 ngày gần đây" còn đúng. `--reset` chỉ xóa 3 quán mẫu, không đụng quán khác.
Cập nhật code mới: `git pull` rồi chạy lại `docker compose up -d --build` (chỉ build lại phần đã đổi, dữ liệu giữ nguyên). Tắt: `docker compose down`. Xem log backend: `docker compose logs -f backend`.

Chạy trong Docker, PhoBERT và Qwen dùng CPU nên chậm hơn chạy trực tiếp trên máy có GPU.

## Chạy nhanh sau khi clone, không dùng Docker (Windows)
Cần cài: Git, Python 3.12, Node.js 20 trở lên. Chạy các lệnh dưới trong **Git Bash**, tại thư mục repo.

**1. Backend** (dùng SQLite, không cần cài PostgreSQL):
```bash
cd backend && python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt
```
```bash
.venv/Scripts/python seed.py
```
```bash
.venv/Scripts/python -m uvicorn app.main:app --reload --env-file ../.env
```
`seed.py` tạo tài khoản demo và 3 quán mẫu (xem đầu file `backend/seed.py`; `--reset` để tạo lại).

**2. Frontend** (mở thêm một cửa sổ Git Bash):
```bash
cd frontend && npm install && npm run dev
```
Mở http://localhost:3000 rồi đăng nhập bằng tài khoản demo.

**3. Bật PhoBERT (không bắt buộc).** Không có model thì backend tự dùng bộ từ điển, web vẫn chạy bình thường.
- Tải `absa-model.zip` ở mục **Releases** của repo trên GitHub, giải nén vào `ml/models/` để có thư mục `ml/models/absa/`.
- Cài torch (máy không có GPU NVIDIA thì bỏ phần `--index-url ...`, pip sẽ cài bản CPU):
```bash
backend/.venv/Scripts/python -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu124
```
- Chạy backend kèm biến môi trường (trong thư mục `backend`):
```bash
NLP_MODEL_DIR=../ml/models/absa .venv/Scripts/python -m uvicorn app.main:app --reload --env-file ../.env
```
Nếu `seed.py` đã chạy trước khi bật PhoBERT, chạy lại `seed.py --reset` (cũng đặt `NLP_MODEL_DIR`) để review mẫu được phân tích bằng PhoBERT.

## Train model (dùng venv của backend)
```bash
backend/.venv/Scripts/python -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu124
```
```bash
backend/.venv/Scripts/python -m pip install -r ml/requirements.txt
```
```bash
cd ml
```
```bash
../backend/.venv/Scripts/python -X utf8 data.py
```
```bash
../backend/.venv/Scripts/python -X utf8 train_baseline.py
```
```bash
../backend/.venv/Scripts/python -X utf8 train_absa.py --epochs 12
```
```bash
../backend/.venv/Scripts/python -X utf8 evaluate.py
```
Kết quả: `ml/reports/results.md`, `ml/reports/confusion_phobert.png`.

Tập test review ngắn (nhóm tự gán nhãn): xem `ml/short_test/HUONG_DAN.md`, kết quả ở `ml/reports/short_results.md`.

Đo và huấn luyện thêm bằng **review thật** (Google Maps, QR) trong DB, theo thứ tự:
1. Tách review thật thành tập đo và tập huấn luyện (không trùng câu): `export_real.py --store <id quán>` → `ml/real_test/`, `ml/real_train/` (không đưa lên git, chia sẻ qua Drive).
2. Nhóm gán nhãn cả hai tập như hướng dẫn trên, thêm `--set real_test` / `--set real_train` vào lệnh `short_test.py init` và `eval`.
3. `short_test.py --set real_train eval` ghi nhãn chuẩn ra `ml/real_train/gold.jsonl`; huấn luyện thêm từ model đang dùng:
```bash
../backend/.venv/Scripts/python -X utf8 train_absa.py --init models/absa --extra real_train/gold.jsonl --out models/absa_real --epochs 3 --lr 1e-5
```
4. `short_test.py --set real_test eval` so sánh "PhoBERT" với "PhoBERT + review thật" → `ml/reports/real_test_results.md`. Bản mới tốt hơn thì chép `models/absa_real` đè lên `models/absa`.

Nhãn chủ quán sửa tay trong web: `export_corrections.py` → `ml/reports/corrections.csv` (xem model hay sai ở đâu).

Đo phát hiện spam (khoảng 3 phút) và mô phỏng cảnh báo bất thường:
```bash
../backend/.venv/Scripts/python -X utf8 eval_spam.py
```
```bash
../backend/.venv/Scripts/python -X utf8 eval_anomaly.py
```
Kết quả: `ml/reports/spam_results.md`, `ml/reports/anomaly_results.md`.

Dữ liệu: bản mirror `clapAI/VLSP2018_SA` trên Hugging Face (VLSP 2018, chỉ dùng cho nghiên cứu).

Bật PhoBERT trong backend: đặt biến môi trường `NLP_MODEL_DIR=D:/DA_CN/ml/models/absa` trước khi chạy uvicorn. Không đặt thì backend dùng bộ từ điển.

## Chạy backend
```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m uvicorn app.main:app --reload --env-file ../.env
```
Dữ liệu demo (3 quán mẫu, tài khoản ghi trong `seed.py`): `.venv/Scripts/python seed.py` (thêm `--reset` để tạo lại)

Không đặt `DATABASE_URL` thì dùng SQLite (`backend/dev.db`).

### PostgreSQL
Bản portable nằm ở `.pg/` (PostgreSQL 16.10, chỉ nghe trên localhost, user và mật khẩu `feedback`, chỉ dùng cho dev). Bật server:
```bash
D:/DA_CN/.pg/pgsql/bin/pg_ctl.exe -D D:/DA_CN/.pg/data -l D:/DA_CN/.pg/log.txt start
```
Rồi đặt biến môi trường trước khi chạy uvicorn:
`DATABASE_URL=postgresql+psycopg://feedback:feedback@localhost:5432/feedback`.
Tắt server:
```bash
D:/DA_CN/.pg/pgsql/bin/pg_ctl.exe -D D:/DA_CN/.pg/data stop
```
Có Docker thì chỉ bật DB bằng `docker compose up -d db` thay cho bản portable.

### Migration (Alembic)
Backend tự chạy `alembic upgrade head` khi khởi động (`app/migrate.py`). Đổi models thì tạo migration mới (trong thư mục `backend`, khi DB đang ở bản mới nhất):
```bash
.venv/Scripts/python -m alembic revision --autogenerate -m "mo ta thay doi"
```
Đọc lại file sinh ra trong `alembic/versions/` trước khi chạy.

Tài liệu API: http://localhost:8000/docs

## Test
```bash
cd backend
.venv/Scripts/python -m pytest tests
```
Chạy trên PostgreSQL: tạo DB riêng `feedback_test` (bị xóa sạch mỗi test), rồi đặt
`TEST_DATABASE_URL=postgresql+psycopg://feedback:feedback@localhost:5432/feedback_test`.

## Chạy frontend
```bash
cd frontend
npm run dev
```
Mở http://localhost:3000. Frontend gọi backend qua proxy `/api/backend/*` (đổi địa chỉ backend bằng biến `BACKEND_URL`).

Thử form QR trên điện thoại: mở dashboard bằng địa chỉ mạng LAN (ví dụ `http://192.168.x.x:3000`), không dùng `localhost`, để mã QR trỏ đúng máy.

## Lấy đánh giá bằng link Google Maps
Trang **Nhập dữ liệu** nhận link của quán trên Google Maps và lấy tối đa 500 đánh giá mới nhất qua [Apify](https://apify.com/compass/google-maps-reviews-scraper). Thêm token vào file `.env` ở thư mục gốc (không commit file này):
```
APIFY_TOKEN=token_của_bạn
```
Chi phí tính trên tài khoản Apify của bạn, khoảng 0,0006 USD mỗi đánh giá. Hệ thống không lấy tên người viết. Chỉ dùng cho mục đích học tập và kiểm tra điều khoản của Google trước khi dùng thật.

## Tóm tắt AI, gợi ý trả lời, báo cáo tuần
Phần AI ("Gợi ý cải thiện" ở Tổng quan, "Gợi ý bằng AI" khi trả lời review) dùng model **Qwen2.5 3B chạy trên máy qua Ollama**: miễn phí, không cần mạng, nội dung review không gửi ra ngoài. Chưa chạy Ollama thì các nút AI báo "Chưa chạy Ollama", phần còn lại của web vẫn chạy.

**Cài Ollama (một lần):** tải bản cài từ https://ollama.com/download hoặc bản portable `ollama-windows-amd64.zip` ở https://github.com/ollama/ollama/releases, rồi tải model (~1,9GB):
```bash
ollama pull qwen2.5:3b
```
Ollama phải đang chạy khi bấm nút AI (bản cài tự chạy nền; bản portable chạy `ollama serve`). Mỗi lần tóm tắt mất khoảng 10–60 giây tùy GPU; máy không có GPU NVIDIA vẫn chạy được nhưng chậm hơn.

Biến môi trường tùy chọn cho backend: `OLLAMA_URL` (mặc định `http://127.0.0.1:11434`), `LLM_MODEL` (mặc định `qwen2.5:3b`, có thể đổi sang model lớn hơn nếu GPU đủ, ví dụ `qwen2.5:7b`).

**Báo cáo tuần qua email:** đặt `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USER`, `SMTP_PASSWORD` (không commit lên git). Với Gmail, `SMTP_PASSWORD` là **App Password** (Google Account → Bảo mật → Mật khẩu ứng dụng), không phải mật khẩu đăng nhập. Thiếu `SMTP_HOST` thì email được lưu thành file trong `backend/outbox/`. Bật báo cáo trong trang Cửa hàng; backend tự gửi lúc 8:00 sáng thứ Hai (giờ VN).

## Chạy production (demo công khai)
- Đặt `APP_ENV=production` cho backend. Backend sẽ không khởi động nếu thiếu `SECRET_KEY` hoặc khóa ngắn hơn 32 ký tự, và tắt `/docs`. Tạo khóa:
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```
- Đặt nginx (hoặc reverse proxy khác) trước frontend và ghi đè header `X-Forwarded-For` bằng IP thật (`proxy_set_header X-Forwarded-For $remote_addr;`). Next.js giữ nguyên header do client gửi, nên thiếu bước này thì giới hạn theo IP có thể bị lách; khi đó chỉ còn trần 30 góp ý/phút cho mỗi quán.
- Trên Windows, `start-demo.bat` chạy cả bộ ở chế độ production và mở ra internet bằng Tailscale Funnel (đặt `SECRET_KEY`, `APP_URL` trong `.env` trước).
- Backend chỉ nghe trên `127.0.0.1` (mặc định của uvicorn), không mở cổng 8000 ra ngoài.
- Không dùng user/mật khẩu `feedback` của PostgreSQL dev.
