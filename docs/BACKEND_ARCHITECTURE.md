# Arsitektur backend SmartCV AI

Backend berjalan dengan FastAPI pada Python 3.12 dan terhubung ke PostgreSQL melalui SQLAlchemy 2.x dan Psycopg 3. Frontend Next.js dapat mengakses API dari `http://localhost:3000`.

## Struktur backend

| Lokasi | Tanggung jawab |
|---|---|
| `apps/api/app/main.py` | Factory aplikasi, lifespan, CORS, route root, dan registrasi route |
| `app/api/deps.py` | Sesi database per request |
| `app/api/v1/` | Router versi 1 dan health check |
| `app/core/` | Pydantic Settings, log, dan penanganan error |
| `app/db/` | Declarative Base, engine dan pool, pemeriksaan PostgreSQL dan pgvector |
| `app/schemas/` | Skema respons kesehatan dan error |
| `app/models/`, `app/repositories/`, `app/services/` | Paket untuk model dan logika yang akan ditambahkan pada tahap berikutnya |
| `tests/unit/`, `tests/integration/` | Pengujian tanpa database dan pengujian baca saja pada instance lokal |
| `alembic/` | Environment migrasi, template autogenerate, dan direktori revisi |

## Route

| GET | Fungsi | Respons |
|---|---|---|
| `/` | Nama, versi, dan status proses | 200 |
| `/health/live` | Proses API merespons | 200 |
| `/health/ready` | PostgreSQL dan operasi pgvector siap | 200 atau 503 |
| `/api/v1/health` | Router versi 1 merespons | 200 |
| `/api/v1/health/database` | Menjalankan `SELECT 1` | 200 atau 503 |
| `/api/v1/health/vector` | Membaca versi ekstensi dan menghitung jarak kosinus | 200 atau 503 |

OpenAPI tersedia di `/openapi.json`, Swagger UI di `/docs`, dan ReDoc di `/redoc`. Error memakai objek `error` dengan `code` dan `message`. Nilai request, pesan exception mentah, dan traceback tidak disertakan pada respons. Log aplikasi menyimpan jenis exception dan lokasi kode. Access log Uvicorn dinonaktifkan karena format bawaannya memuat URL mentah.

## Pengaturan environment

Pydantic Settings membaca `.env` dari root proyek dengan path absolut. Environment variable proses dengan prefiks `SMARTCV_` memiliki prioritas. Contohnya `SMARTCV_DEBUG` dan `SMARTCV_DATABASE_URL`. Nama di `.env` tetap tanpa prefiks. Nilai kosong diabaikan. CORS mengizinkan origin `FRONTEND_URL` dan tambahan dari `CORS_ORIGINS` dalam format array JSON, misalnya `["http://127.0.0.1:3000"]`. `DEBUG` meningkatkan verbositas log di luar production. `APP_SECRET_KEY` dicadangkan untuk konfigurasi aplikasi. JWT memakai kunci khusus JWT_SECRET_KEY.

| Variabel | Default atau perilaku |
|---|---|
| `APP_NAME` | `SmartCV AI` |
| `APP_ENV` | `development` |
| `APP_VERSION` | `0.1.0` |
| `DEBUG` | `false` |
| `DATABASE_URL` | Kosong sampai pengguna mengisi kredensial lokal |
| `APP_SECRET_KEY` | Kosong, dicadangkan untuk tahap berikutnya |
| `FRONTEND_URL` | `http://localhost:3000` |
| `CORS_ORIGINS` | `[]` |
| `API_V1_PREFIX` | `/api/v1` |
| `LOG_LEVEL` | `INFO` |

URL database dibatasi ke driver `postgresql+psycopg`, akun `smartcv_app`, host `127.0.0.1`, port `5433`, dan database `smartcv_ai`. Query parameter URL ditolak agar target koneksi tidak dapat ditimpa. Simpan URI yang berisi password di `.env` lokal yang diabaikan Git. [Panduan database](DATABASE_SETUP.md)

## Sesi dan tipe vector

Lifespan membangun engine lazily saat URL tersedia. Pool menyimpan hingga lima koneksi reguler dan lima koneksi overflow, dengan `pool_pre_ping`, waktu tunggu pool lima detik, dan waktu koneksi Psycopg tiga detik. Sesi ditutup pada akhir request dan transaksi terbuka di-rollback saat penutupan. Engine dilepas saat shutdown. [Dokumentasi pool SQLAlchemy](https://docs.sqlalchemy.org/en/21/core/pooling.html)

Untuk model SQLAlchemy pada tahap berikutnya, gunakan `pgvector.sqlalchemy.VECTOR(dimensi)` dan tentukan dimensi berdasarkan model embedding yang dipakai. Angka tiga hanya dipakai pada health probe. Operator SQLAlchemy yang tersedia meliputi:

| Ekspresi kolom | Operasi |
|---|---|
| `embedding.cosine_distance(query_vector)` | Jarak kosinus `<=>` |
| `embedding.max_inner_product(query_vector)` | Inner product negatif `<#>`. Urutan menaik menempatkan skor terbesar di atas |
| `embedding.l2_distance(query_vector)` | Jarak Euclidean `<->` |

[Dokumentasi operasi pgvector](https://github.com/pgvector/pgvector/tree/v0.8.6)

## Alembic dan verifikasi

`alembic/env.py` menggunakan `Base.metadata` dan URL dari Pydantic Settings untuk operasi online. Impor model terpetakan di `app/models/__init__.py` saat model ditambahkan agar Alembic dapat melihatnya. Template revisi mendukung autogenerate. Revisi autentikasi membuat tabel akun, sesi, profil, dan penyimpanan reset internal. Lihat [desain autentikasi](AUTHENTICATION_DESIGN.md). [Dokumentasi autogenerate](https://alembic.sqlalchemy.org/en/latest/autogenerate.html)

Jalankan semua perintah dari `apps/api` menggunakan venv proyek.

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
python -m pytest
python -m pytest -m "not integration"
python -m pytest -m integration
python -m ruff check .
python -m compileall app
python -m alembic heads
```

Unit test mencakup routing, pengaturan, sesi, CORS, dan penanganan error. Integration test memeriksa identitas koneksi SQLAlchemy, `SELECT 1`, readiness, versi pgvector, dan operasi jarak kosinus dengan kueri baca saja. Jika kredensial belum disiapkan, integration test dilewati dengan alasan eksplisit.
