# SmartCV AI

SmartCV AI adalah proyek untuk membantu pengguna menyusun, meninjau, dan menyesuaikan CV dengan lowongan kerja. AI dapat mengusulkan perbaikan untuk ditinjau. Pengguna memegang kendali penuh atas isi CV dan menentukan perubahan yang akan diterapkan.

Workspace ini berada di `D:\Projek CV\smartcv-ai`. Pengembangan lokal memakai Node.js 22, Next.js, React dan TypeScript untuk web, Python 3.12 dan FastAPI untuk API, serta PostgreSQL 17 dengan pgvector. Dokumentasi integrasi tersedia di [arsitektur sistem](docs/SMARTCV_AI_SYSTEM_ARCHITECTURE.md).

## Instalasi untuk checkout baru

Siapkan cluster SmartCV terpisah sesuai [panduan database](docs/DATABASE_SETUP.md). Buat `.env` dari `.env.example` jika belum tersedia. Isi konfigurasi database dan JWT secara lokal menggunakan editor. CI lokal dan pengujian membutuhkan requirements development. Untuk workspace yang sudah memiliki dependensi, lanjutkan langsung ke startup.

```powershell
Set-Location 'D:\Projek CV\smartcv-ai\apps\api'
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Set-Location 'D:\Projek CV\smartcv-ai\apps\web'
npm.cmd ci
```

## Startup dan shutdown

Terminal pertama menjalankan PostgreSQL khusus SmartCV.

```powershell
$pgBin = 'D:\Projek Skripsi\.localdb\pgsql\pgsql\bin'
$smartcvData = 'D:\Projek CV\smartcv-ai-data'
$smartcvLog = 'D:\Projek CV\smartcv-ai-logs\postgresql.log'
& (Join-Path $pgBin 'pg_ctl.exe') -D $smartcvData -l $smartcvLog -w -t 60 start
```

Terminal kedua menjalankan FastAPI. Dari folder API, jalankan `.\.venv\Scripts\python.exe -m alembic upgrade head` jika skema SmartCV belum mencapai head.

```powershell
Set-Location 'D:\Projek CV\smartcv-ai\apps\api'
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal ketiga menjalankan frontend.

```powershell
Set-Location 'D:\Projek CV\smartcv-ai\apps\web'
npm.cmd run dev -- --hostname 127.0.0.1 --port 3000
```

Buka [dashboard](http://localhost:3000/dashboard) dan [readiness API](http://127.0.0.1:8000/health/ready). Untuk berhenti, tekan Ctrl+C di frontend dan API, lalu hentikan PostgreSQL dari terminal pertama.

```powershell
& (Join-Path $pgBin 'pg_ctl.exe') -D $smartcvData -m smart -w -t 60 stop
```

## Pengujian

```powershell
Set-Location 'D:\Projek CV\smartcv-ai\apps\api'
.\.venv\Scripts\python.exe -m pytest tests
.\.venv\Scripts\python.exe -m ruff check app alembic tests ..\ml ..\..\scripts
Set-Location 'D:\Projek CV\smartcv-ai'
& './apps/api/.venv/Scripts/python.exe' -m pytest apps/ml/tests
Set-Location 'D:\Projek CV\smartcv-ai\apps\web'
npm.cmd run test -- --maxWorkers=1
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
```

[Panduan pengguna](docs/SMARTCV_AI_USER_GUIDE.md), [uji Edge](docs/END_TO_END_TEST_REPORT.md), dan [status audit](docs/SMARTCV_AI_FINAL_STATUS.md).

Hasil verifikasi 2 Desember 2026 tersedia di [kesiapan rilis lokal](docs/SMARTCV_AI_RELEASE_READINESS.md). Lihat [panduan pemeliharaan PowerShell](docs/SMARTCV_AI_MAINTENANCE_GUIDE.md) untuk startup, shutdown, tes, backup dan pemulihan.

SmartCV menyediakan 13 template dengan pratinjau visual, warna per CV, serta pengaturan foto dan penempatan bagian pada template baru. Buka **My CVs**, pilih **Create CV** atau **Change template**, lalu gunakan **Design settings**. Pembaruan ini membutuhkan migrasi SmartCV `0006_cv_design_settings`. [Panduan dan delapan hasil render](docs/ADVANCED_CV_TEMPLATE_SYSTEM.md)

## Struktur workspace

```text
smartcv-ai/
├── apps/
│   ├── web/              # Antarmuka web
│   └── api/              # Layanan API
├── datasets/
│   ├── raw/
│   │   ├── incoming/     # Salinan data yang baru diterima
│   │   ├── resumes/      # Data CV mentah
│   │   ├── jobs/         # Data lowongan mentah
│   │   └── matches/      # Data kecocokan CV dan lowongan
│   ├── interim/         # Hasil pengolahan sementara
│   ├── processed/       # Data yang telah diolah
│   ├── annotations/     # Anotasi dan label
│   ├── splits/          # Pembagian data latih, validasi, dan uji
│   └── metadata/        # Skema dan informasi sumber dataset
├── database/
│   ├── migrations/      # Migrasi untuk database SmartCV AI
│   └── seeds/           # Data awal untuk database SmartCV AI
├── scripts/             # Skrip pengembangan dan pengolahan data
├── models/              # Artefak model
├── docs/                # Dokumentasi proyek
├── tests/               # Pengujian proyek
├── .env.example         # Template variabel lingkungan tanpa kredensial
├── .gitignore           # Aturan pengecualian Git
├── AGENTS.md            # Aturan pengembangan
└── README.md           # Gambaran proyek dan struktur workspace
```

## Workspace frontend

[Dashboard lokal](http://localhost:3000/dashboard) menampilkan CV terbaru, statistik dari API, dan tindakan utama. Sidebar menghubungkan dashboard, daftar CV, repository, profil, pengaturan akun, dan bantuan. Lihat [panduan frontend dan UX](docs/FRONTEND_UI_UX.md) untuk alur navigasi dan verifikasi.

## Flexible CV Builder

Dashboard [Your CVs](http://localhost:3000/dashboard/cvs) memungkinkan pengguna membuat, menyesuaikan, menggandakan, dan mengarsipkan CV. Editor mendukung 10 jenis CV, lima template, dan preview HTML/CSS dalam bahasa Indonesia atau Inggris. Pengguna memilih setiap section dan entri. Konten yang dipilih disimpan sebagai snapshot per CV dan dapat diperbarui dari repository setelah pengguna mengonfirmasi.

Lihat [panduan Flexible CV Builder](docs/FLEXIBLE_CV_BUILDER.md) dan [audit database](docs/DATABASE_INTEGRITY_AUDIT.md) untuk skema, revisi saat ini dan verifikasi.

## Ekspor PDF

Dari editor CV, pilih **Download PDF** untuk mengekspor revisi tersimpan ke format A4 atau Letter. Preview dan PDF memakai renderer HTML yang sama. Pengaturan ekspor meliputi margin, penomoran, header yang didukung template, dan pencetakan latar.

Lihat [panduan ekspor PDF](docs/PDF_EXPORT.md) untuk instalasi Chromium di cache pengguna Windows, opsi API, dan cara menjalankan pengujian.

## Impor CV lama

Buka [Resume Parser](http://localhost:3000/dashboard/ai/resume-parser) untuk mengekstrak informasi dari PDF atau DOCX. Periksa bukti, edit saran, dan pilih entri yang ingin disimpan ke My Repository. Lihat [panduan Resume Parser](docs/RESUME_PARSING.md).

## Baseline Resume–Job Matching

CLI lokal mengurutkan CV sintetis dengan cakupan skill, TF-IDF, word/character n-gram, dan Reciprocal Rank Fusion. Validasi memilih konfigurasi sebelum evaluasi test. Lihat [panduan baseline](docs/BASELINE_MATCHING.md) dan [hasil eksperimen](docs/BASELINE_EXPERIMENT_RESULTS.md).

## Hybrid AI Job Matching

Buka [Job Matching](http://localhost:3000/dashboard/ai/job-matching) untuk menganalisis satu atau beberapa CV tersimpan. Halaman menampilkan skor semantik, leksikal, skill dan atribut serta kutipan dari CV yang dipilih. Lihat [arsitektur dan API](docs/HYBRID_MATCHING_ARCHITECTURE.md) dan [hasil eksperimen](docs/HYBRID_EXPERIMENT_RESULTS.md).

## Asisten penulisan CV

Pilih CV tersimpan di menu **CV Assistant** untuk membuat ringkasan, menyunting deskripsi, menerjemahkan, meninjau tulisan untuk ATS dan menyesuaikannya dengan lowongan. Gemini memproses cuplikan yang relevan setelah pengguna menyetujui pengiriman. Pengguna meninjau bukti dan mengonfirmasi setiap perubahan sebelum disimpan. Riwayat perubahan memungkinkan pemulihan teks semula. [Buka CV Assistant](http://localhost:3000/dashboard/ai/cv-assistant) · [Arsitektur dan konfigurasi](docs/LLM_ASSISTANT_ARCHITECTURE.md) · [Evaluasi sintetis](docs/LLM_QUALITY_EVALUATION.md).

## Dataset dan konfigurasi lokal

Ketiga file Parquet asli berada di `D:\Projek CV`. Salinan kerja berada di `datasets/raw/incoming/`. Dataset lokal dan artefak matching diabaikan oleh Git. Untuk checkout baru, ikuti [panduan pipeline](docs/AI_DATA_PIPELINE.md) dan [setup matching](docs/HYBRID_MATCHING_ARCHITECTURE.md).

`.env.example` mendokumentasikan variabel untuk database, JWT, dan penyedia LLM. Isi kredensial pada `.env` yang diabaikan Git. Gunakan database khusus SmartCV dan ikuti [aturan pengembangan](AGENTS.md).

Direktori pada kerangka awal dibuat di workspace lokal. Direktori kosong akan muncul di repositori Git setelah berisi file yang dilacak.
