---
sdk: gradio
app_file: app.py
---

# لمسة زين لخدمات الإنترنت

Arabic, RTL ISP storefront and private owner dashboard built with FastAPI, async SQLAlchemy, and PostgreSQL/SQLite.

## Run locally

1. Use Python 3.10 or newer.
2. Create and activate a virtual environment, then install `requirements.txt`.
3. Copy `.env.example` to `.env` and set a unique admin password and a random `SECRET_KEY` (at least 32 characters). The workspace `.env` contains local starter credentials; replace them before any shared or internet-facing deployment.
4. Start from the project directory:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```

The app tests PostgreSQL on startup and switches to `./lamsat_zain.db` if PostgreSQL is unavailable. Initial Aleppo sample data is seeded into an empty database. Open `http://127.0.0.1:8000/` for the storefront and `/admin` for the owner dashboard.

Set `COOKIE_SECURE=true` behind HTTPS. Admin sessions are signed, HttpOnly, SameSite=Strict, expire after 12 hours, and failed login attempts are blocked in memory for 10 minutes after five failures. The brute-force state is process-local; use a shared rate limiter when deploying multiple workers.

The dashboard map uses Leaflet and OpenStreetMap tiles, so map tiles require an internet connection. Public endpoints return only aggregate counts, active plans, and in-stock products; subscriber records and map coordinates require an admin session.
