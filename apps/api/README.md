# Backend SmartCV AI

Fondasi FastAPI untuk pemeriksaan aplikasi, PostgreSQL, dan pgvector. Jalankan perintah dari `D:\Projek CV\smartcv-ai\apps\api` menggunakan PowerShell.

```powershell
Set-Location 'D:\Projek CV\smartcv-ai\apps\api'
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API dan liveness di `http://localhost:8000/` dan `http://localhost:8000/health/live`.
- Readiness di `http://localhost:8000/health/ready`.
- Swagger UI di `http://localhost:8000/docs` dan ReDoc di `http://localhost:8000/redoc`.

Salin `.env.example` ke `.env` pada root proyek bila belum tersedia. Isi `DATABASE_URL` secara lokal dengan kredensial `smartcv_app`. Format dan URL encoding password dijelaskan pada [panduan database](../../docs/DATABASE_SETUP.md). Tanpa URL, API dapat berjalan dan health check untuk dependency mengembalikan 503.

```powershell
python -m pytest
python -m pytest -m "not integration"
python -m pytest -m integration
python -m ruff check .
python -m compileall app
```

Integration test membaca cluster SmartCV AI. Jika `DATABASE_URL` kosong, pytest melewati integration test dengan alasan eksplisit. Lengkapi pengaturan sebelum mengandalkan hasil readiness.

```powershell
python -m alembic heads
```

Alembic mengelola revisi autentikasi. Gunakan `python -m alembic current` untuk melihat revisi yang diterapkan pada database lokal.

Autentikasi memerlukan JWT_SECRET_KEY di .env lokal. Lihat [desain autentikasi](../../docs/AUTHENTICATION_DESIGN.md) untuk endpoint dan kebijakan sesi, serta [arsitektur backend](../../docs/BACKEND_ARCHITECTURE.md) untuk health check dan database.

Personal Data Repository tersedia melalui API /api/v1 dan halaman Next.js /dashboard/repository. Lihat [panduan repository](../../docs/PERSONAL_DATA_REPOSITORY.md) untuk kategori, skema, kepemilikan, pengujian, serta cara menjalankan frontend lokal.
