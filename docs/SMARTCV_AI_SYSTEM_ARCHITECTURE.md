# Arsitektur sistem SmartCV AI

Pengembangan berjalan di Windows lokal. Next.js dengan React, TypeScript, Tailwind dan TanStack Query menyediakan workspace. FastAPI menggunakan Python 3.12, SQLAlchemy, Psycopg dan Alembic. PostgreSQL 17 di port 5433 menyimpan akun, sesi, repository, CV, snapshot dan riwayat persetujuan.

| Jalur | Alur data |
| --- | --- |
| Browser → API | Komponen workspace memakai HTTP JSON, Bearer access token dan refresh cookie HttpOnly. CORS dan operasi cookie memakai origin frontend terdaftar. |
| Akun → repository | Argon2id menyimpan hash password. API menegakkan sesi aktif dan pemilik entri. |
| Dokumen → parser → repository | PDF/DOCX diproses di subprocess dengan batas. Bukti dan hasil sementara ditinjau dan diimpor melalui pilihan pengguna. |
| Repository → CV | Item yang dipilih disalin menjadi snapshot milik satu CV. Editor mengelola template, personal details, visibilitas dan revisi. |
| CV → PDF | HTML preview dan PDF memakai renderer serta filter bagian/item yang sama. Browser PDF diisolasi untuk render lokal. |
| CV → matching | Artefak baseline menyediakan model pembanding dan kanal leksikal. Hybrid memakai encoder lokal, kanal skill dan atribut, menyertakan kutipan dan gap. |
| CV dan lowongan → Gemini | Asisten memuat target snapshot milik pengguna, membatasi dan meredaksi konteks, lalu meminta persetujuan setiap pengiriman eksternal. Model mengembalikan JSON yang divalidasi. |
| Draf → revisi | Pengguna menilai, mengedit atau menolak draf. Backend memvalidasi kembali pilihan, mengunci revisi dan mencatat teks lama untuk pemulihan. |

Mode startup lokal dan katalog dokumen tersedia di [README](../README.md). Lihat [database](DATABASE_INTEGRITY_AUDIT.md), [keamanan](SECURITY_AUDIT.md), [privasi](DATA_PRIVACY_AUDIT.md), dan [kontrak asisten](LLM_ASSISTANT_ARCHITECTURE.md).
