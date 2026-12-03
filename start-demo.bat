@echo off
rem Chay ban that de mo ra internet (Tailscale Funnel). Dung khi demo; khi sua code thi dung start.bat.
rem Can: .env co SECRET_KEY va APP_URL, da cai Tailscale. Tat: dong tung cua so, web tren internet tat theo.
set ROOT=%~dp0

start "PostgreSQL" "%ROOT%.pg\pgsql\bin\postgres.exe" -D "%ROOT%.pg\data" -p 5432

start "Ollama" cmd /k "set OLLAMA_MODELS=%ROOT%.ollama\models&& set OLLAMA_HOST=127.0.0.1:11434&& "%ROOT%.ollama\ollama.exe" serve"

timeout /t 4 /nobreak >nul

start "Backend" cmd /k "cd /d "%ROOT%backend" && set APP_ENV=production&& set NLP_MODEL_DIR=%ROOT%ml\models\absa&& set DATABASE_URL=postgresql+psycopg://feedback:feedback@localhost:5432/feedback&& .venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --env-file ..\.env"

rem chi nghe 127.0.0.1: nguoi ngoai chi vao duoc qua Tailscale (https)
start "Frontend" cmd /k "cd /d "%ROOT%frontend" && npm run build && npm start -- -H 127.0.0.1"

start "Tailscale" cmd /k ""%ProgramFiles%\Tailscale\tailscale.exe" funnel 3000"

echo Cho khoang 1 phut, dia chi web nam trong cua so Tailscale.
pause
