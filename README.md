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

## Dataset dan konfigurasi lokal

Ketiga file Parquet asli berada di `D:\Projek CV`. Saat pengolahan dimulai, salinan kerja dapat ditempatkan di `datasets/raw/incoming/`. Isi `datasets/` diabaikan oleh Git.

`.env.example` berisi nama variabel untuk koneksi database dan penyedia LLM. Saat integrasi dimulai, isi kredensial di `.env` lokal. Gunakan database khusus SmartCV AI dan ikuti [aturan pengembangan](AGENTS.md).

Direktori pada kerangka awal dibuat di workspace lokal. Direktori kosong akan muncul di repositori Git setelah berisi file yang dilacak.
