# Audit integritas database

Inspeksi hanya-baca dilakukan pada `smartcv_ai`, `127.0.0.1:5433`, sebagai `smartcv_app` pada 28 November 2026. Ekstensi `vector` 0.8.6 aktif pada PostgreSQL 17.11. Rantai Alembic linear dari `0001_auth_tables`, `0002_password_reset`, `0003_personal_repository`, `0004_cv_builder` hingga `0005_cv_assistant`. `alembic current` melaporkan head dan `alembic check` tidak mendeteksi operasi upgrade baru.

| Objek | Hasil katalog schema public |
| --- | ---: |
| Tabel termasuk alembic_version | 31 |
| Foreign key tervalidasi | 42 / 42 |
| Primary key | 31 |
| Unique constraint | 29 |
| Check constraint | 20 |
| Indeks valid | 96 / 96 |

- `cv_sections` dan `cv_assistant_history` merujuk pasangan `(user_id, cv_id)` pada CV dengan cascade. Item merujuk `(user_id, cv_id, section_id)` pada bagian yang sama. Riwayat menyimpan teks sebelum dan sesudah pada transaksi persetujuan.
- Tidak ada RLS aktif pada tabel public. Batas antar-pengguna ditegakkan melalui sesi aktif, filter kepemilikan di aplikasi, serta foreign key yang menghalangi hubungan lintas pemilik pada hierarki CV. Akun SQL aplikasi memiliki akses lintas baris untuk menjalankan layanan. Pengujian lintas pemilik dilakukan melalui API dengan dua akun sintetis.
- Operator pgvector diuji pada dua vektor tiga dimensi. Jarak Euclidean `1,41421356`, jarak kosinus `1,0`, dan negative inner product `0`. Katalog tidak menunjukkan kolom `vector` pada tabel public. Matching saat ini membaca embedding berkas lokal sehingga tidak memakai indeks ANN PostgreSQL.
- Visibilitas item memanfaatkan metadata JSONB snapshot yang sudah ada dan tetap mengunci revisi induk. Tidak diperlukan migrasi atau downgrade.
- Cluster lama pada port 5432 berada di luar target. Semua eksperimen mutasi menggunakan transaksi fixture yang di-rollback.

[Lokasi cluster dan perintah operasional](DATABASE_SETUP.md).
