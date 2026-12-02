# Kesiapan rilis SmartCV AI

**CONDITIONALLY READY untuk penggunaan lokal.** Audit 2 Desember 2026 menilai fitur utama pada lingkungan Windows dan cluster SmartCV terpisah. Verifikasi aksesibilitas dengan screen reader dan kesiapan perimeter publik masih terbatas. Hasil ini berlaku pada konfigurasi loopback yang diuji.

## Produk, modul, dan arsitektur

SmartCV membantu pengguna menyimpan pengalaman, menyusun beberapa CV, mengekspor PDF, mengimpor CV, menilai relevansi terhadap lowongan, dan meninjau usulan perbaikan teks. Modul yang diverifikasi mencakup dashboard dan akun, 15 kategori repository pribadi, 10 tipe CV, lima template, ekspor PDF, Resume Parser, baseline dan hybrid matching, serta CV Assistant.

Next.js 16.4.6, React 19.3.1, TypeScript 5.9.3, Tailwind 4.3.3, shadcn/ui dan Radix membentuk web di Node.js 22.12.0. FastAPI 0.165.0 di Python 3.12.6 mengelola endpoint dan kepemilikan data dengan SQLAlchemy 2.1.9 serta Alembic 1.20.1. PostgreSQL 17.11 dan pgvector 0.8.6 berjalan pada 5433. Model matching lokal memakai PyTorch CPU 2.15.0, Sentence Transformers 6.3.0 dan scikit-learn 1.9.1.

Web memakai API lokal. Penyimpanan menyusun CV dari snapshot dan item yang dipilih pengguna. Renderer HTML menjadi sumber preview dan PDF. Inference matching memakai artefak MiniLM, E5, baseline dan hybrid yang terdokumentasi. Asisten memproses konteks yang dipilih setelah consent, mengirim konteks yang telah disaring ke Google Gemini `gemini-flash-lite-latest`, kemudian menguji schema dan bukti dari usulan. Aksi terpisah dengan konfirmasi dan revision diperlukan saat menerapkan usulan. Riwayat memungkinkan pemulihan. [Arsitektur](SMARTCV_AI_SYSTEM_ARCHITECTURE.md)

## Bukti kesiapan

| Area | Hasil dan detail |
|---|---|
| Fitur dan startup | FastAPI, pgvector, halaman dashboard dan penolakan sesi kosong terverifikasi. Edge menguji akun sintetis, route utama, preview dan unduhan. [Stabilitas](FINAL_APPLICATION_STABILITY_REPORT.md) |
| Tes dan performa | Regresi backend, ML, Vitest dan Edge, lint, typecheck serta build dicatat bersama pengukuran per tahap. Matching tunggal 105,12 ms median, perbandingan dua CV 94,94 ms median, PDF 0,642–3,636 detik. [Regresi](PROMPT_18_REGRESSION_REPORT.md) |
| Dependency | Tiga advisori tooling ditangani pada rantai minimatch dan cross-spawn. Audit akhir semua dan produksi masing-masing melaporkan nol. [Dependency](DEPENDENCY_SECURITY_FINAL_REPORT.md) |
| Keamanan dan privasi | Tes ownership, sesi, validasi upload, consent, redaksi dan persetujuan saran. Pemindaian kredensial dan pola kunci pada source, bundle dan log tidak mendeteksi kecocokan. [Keamanan](FINAL_SECURITY_AND_PRIVACY_REPORT.md) |
| Aksesibilitas | Pengukuran kontras sampel, navigasi keyboard, dialog, tab parser dan delapan lebar layar. Analisis screen reader mengandalkan pohon semantik. [Aksesibilitas](ACCESSIBILITY_FINAL_AUDIT.md) |
| AI | Gemini menerima 21/21 skenario Prompt 18. Korpus deterministik 68 skenario menerima 35 didukung dan menahan 33 lainnya, termasuk replay atribusi tim dari live. [Gemini](GEMINI_FINAL_VERIFICATION.md) · [Grounding](AI_FACTUAL_ACCURACY_FINAL_REPORT.md) |
| Integritas | Hash 129/129, pgvector aktif, `0005_cv_assistant`, 42 FK dan 96 indeks valid, branch `main`. [Integritas](FINAL_PROJECT_INTEGRITY_REPORT.md) |

## Keterbatasan

- **Kritis dan tinggi.** Audit lokal tidak menemukan penghambat kritis atau tinggi pada alur utama yang diuji.
- **Medium.** Verifikasi audio Narrator atau NVDA, seluruh state WCAG, dan perimeter HTTPS publik berada di luar bukti. Penyebab pasti 429 historis dan kuota masa depan bergantung pada data akun provider. Validasi berbasis aturan dan korpus kecil tetap bisa melewatkan klaim pada input baru.
- **Rendah.** Latensi cold-start dan CPU bervariasi. Pemulihan password publik belum terhubung ke kanal pengiriman. Role database aplikasi memakai otorisasi pada layanan. RLS belum diterapkan.
- **Opsional.** Pengukuran aksesibilitas lintas browser dan pengujian beban multi-instance dapat dilakukan bila konfigurasi deployment memerlukannya.

## Instalasi, startup, dan pemeliharaan

Siapkan cluster SmartCV, Python 3.12 venv dan Node 22. Instal `requirements-dev.txt` dari `apps/api` dan jalankan `npm.cmd ci` dari `apps/web` pada checkout baru. Atur `.env` melalui editor lokal. Panduan pemeliharaan menyediakan perintah PowerShell yang lengkap untuk `pg_ctl`, Alembic, Uvicorn, Next.js, tes, backup dan restore ke database uji baru.

Urutan startup adalah PostgreSQL 5433 → FastAPI 8000 → Next.js 3000. Shutdown dimulai dari Next.js dan FastAPI dengan Ctrl+C, lalu PostgreSQL dengan `pg_ctl -m smart` pada direktori data SmartCV. Untuk pemeliharaan berkala, periksa advisori dan versi engine, jalankan regresi setelah pembaruan, verifikasi hash model serta dataset, dan uji pemulihan dump di database terpisah. [Panduan PowerShell](SMARTCV_AI_MAINTENANCE_GUIDE.md)
