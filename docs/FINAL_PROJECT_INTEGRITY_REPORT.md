# Integritas akhir proyek

## Dataset dan model

| Pemeriksaan SHA-256 | Cocok |
|---|---:|
| Semua file yang dicatat sebelum pengujian, termasuk tiga Parquet asli | 129/129 |
| Manifest preprocessing, termasuk 9 rujukan untuk sumber, incoming dan salinan terorganisasi | 30/30 |
| Manifest baseline model beku | 2/2 |
| Manifest hybrid aktif dan beku | 2/2 |
| Manifest embedding E5 | 21/21 |
| Manifest embedding MiniLM | 22/22 |

Pemeriksaan manifest mencakup processed, split, serta artefak matching dan embedding. Sebuah file `.lock` cache Hugging Face muncul saat encoder E5 dimuat; file model dan semua 129 file awal cocok. Git tidak menunjukkan perubahan dataset atau model yang dilacak. Hasil eksperimen historis tetap dapat dirujuk melalui manifest beku dan [audit matching](MATCHING_SYSTEM_AUDIT.md).

## Database

Database yang diperiksa adalah `smartcv_ai` dengan role `smartcv_app` pada 127.0.0.1:5433. Snapshot agregat hanya-baca merekam PostgreSQL 17.11, pgvector 0.8.6, revision `0005_cv_assistant`, 42/42 FK tervalidasi, 96/96 indeks valid dan siap. Query vektor sintetis menghasilkan jarak kosinus 0,008539866. `alembic check` melaporkan skema sesuai model saat verifikasi. Pengujian database memakai transaksi rollback dan audit hanya mencatat hitungan agregat.

Hitungan semua 31 tabel cocok sebelum dan sesudah rangkaian regresi. Tidak ada profil, CV, atau akun nyata yang diperiksa isinya. Pemeriksaan setelah shutdown menemukan tiga port lokal bebas dan nol proses aplikasi pada PID startup audit.

## Git dan batas lingkungan

Branch `main` dan HEAD `f7d9276` menjadi titik awal dan akhir. Perubahan bekerja secara lokal, termasuk hasil audit Prompt 17 yang sudah berada di working tree. Target database lama berada di luar koneksi dan pelaksanaan uji. Adapter AI memakai referensi konfigurasi Gemini yang sudah tersedia. [Audit awal](PROMPT_18_INITIAL_AUDIT.md) · [Panduan cluster SmartCV](DATABASE_SETUP.md)
