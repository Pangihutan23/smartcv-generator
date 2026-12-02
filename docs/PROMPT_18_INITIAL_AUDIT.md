# Audit awal Prompt 18

Pemeriksaan 2 Desember 2026 pada workspace SmartCV lokal. Git berada di `main` pada `f7d9276` dengan 29 file tracked yang telah berubah dan 16 file untracked. Perubahan dari Prompt 17 menjadi titik awal audit.

| Temuan | Status Prompt 17 | Status saat audit dimulai | Tindakan |
|---|---|---|---|
| Akses lokal dan skema SmartCV | 42 FK dan 96 indeks valid | **Resolved**. Cluster SmartCV awalnya berhenti. Setelah startup, `0005_cv_assistant (head)` dan `alembic check` lulus | Pakai skema aktif untuk tes dalam transaksi rollback |
| Dependency Python | Lingkungan lokal tersedia | **Resolved**. Python 3.12.6 dan `pip check` bersih | Jalankan ulang suite backend dan ML |
| Dependency npm | 10 entri moderate di tooling | **Still open**. Audit saat mulai mendeteksi 11 entri teks atau 12 entri JSON yang berasal dari tiga advisori. Audit produksi tetap 0 | Tinjau dan perbarui rantai tooling yang terdampak, lalu ulangi audit dan build |
| Gemini live | 14 JSON valid dari 16 skenario, berhenti saat HTTP 429 | **Partially resolved**. Provider aktif pada konfigurasi, penyebab 429 historis belum tersedia dalam bukti | Uji lanjutan sintetis dan verifikasi jeda berdasarkan sinyal provider |
| Penanganan HTTP 429 | Pesan umum dan audit berhenti | **Still open**. Adapter saat mulai menyatukan HTTP 429 provider dan kondisi sibuk lokal | Tangani `Retry-After`, simpan cooldown proses, dan uji jalur JSON serta NDJSON |
| Aksesibilitas | Uji navigasi dan ukuran layar tersedia | **Partially resolved**. Parser dan Matching belum memiliki landmark utama. Tab parser belum dapat dipindah dengan panah. Warna batas kontrol terlalu pucat | Perbaiki komponen terkait dan ukur di Edge |
| Validasi saran AI | 18/18 didukung, 14/14 ditolak | **Partially resolved**. Baseline lintas 66 skenario mengizinkan 4 klaim yang seharusnya ditahan, pada ketidakpastian tanggal dan arah rentang tahun | Tambah aturan terarah dan ulangi kedua korpus |
| Verifikasi rilis | Status Prompt 17 bersyarat | **Still open**. Diperlukan regresi setelah remediasi, startup, shutdown, dan verifikasi artefak | Simpan bukti per area dan simpulkan kesiapan |

Versi frontend terpasang saat audit dimulai adalah Node.js 22.12.0, npm 10.9.0, Next.js 16.4.6, React 19.3.1, TypeScript 5.9.3 dan Tailwind CSS 4.3.3. Backend dan ML memakai FastAPI 0.165.0, SQLAlchemy 2.1.9, Alembic 1.20.1, psycopg 3.3.9, PyTorch 2.15.0+cpu, Sentence Transformers 6.3.0 dan scikit-learn 1.9.1. Konfigurasi baca-saja adapter menunjukkan Google Gemini `gemini-flash-lite-latest` dan timeout 35 detik.

Rujukan historis [status Prompt 17](SMARTCV_AI_FINAL_STATUS.md), [audit keamanan](SECURITY_AUDIT.md), [evaluasi LLM](LLM_QUALITY_EVALUATION.md), [end-to-end](END_TO_END_TEST_REPORT.md), [frontend](FRONTEND_FINAL_AUDIT.md), [performa](BACKEND_PERFORMANCE_AUDIT.md), dan [integritas](PROJECT_INTEGRITY_REPORT.md).
