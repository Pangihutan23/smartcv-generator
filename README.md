# SmartCV AI

SmartCV AI adalah proyek untuk membantu pengguna menyusun, meninjau, dan menyesuaikan CV dengan lowongan kerja. AI dapat mengusulkan perbaikan untuk ditinjau. Pengguna memegang kendali penuh atas isi CV dan menentukan perubahan yang akan diterapkan.

Workspace ini berada di `D:\Projek CV\smartcv-ai`. Pengembangan direncanakan berjalan secara lokal di Windows dengan Node.js 22 untuk web, Python 3.12 untuk API, dan PostgreSQL 17 untuk penyimpanan. Pengembangan dilakukan tanpa Docker.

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

Lihat [panduan Flexible CV Builder](docs/FLEXIBLE_CV_BUILDER.md) untuk menjalankan fitur secara lokal, memeriksa skema PostgreSQL pada revisi `0004_cv_builder`, dan menjalankan pengujian.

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

Ketiga file Parquet asli berada di `D:\Projek CV`. Saat pengolahan dimulai, salinan kerja dapat ditempatkan di `datasets/raw/incoming/`. Isi `datasets/` diabaikan oleh Git.

`.env.example` berisi nama variabel untuk koneksi database dan penyedia LLM. Saat integrasi dimulai, isi kredensial di `.env` lokal. Gunakan database khusus SmartCV AI dan ikuti [aturan pengembangan](AGENTS.md).

Direktori pada kerangka awal dibuat di workspace lokal. Direktori kosong akan muncul di repositori Git setelah berisi file yang dilacak.
