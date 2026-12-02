# Laporan integritas proyek

- Branch awal main mengarah ke `f7d9276` dan bersih. Hasil Prompt 17 disimpan pada working tree. Periksa `git status` untuk daftar perubahan audit.
- `.env`, virtual environment, node_modules, dataset privat, model, cache dan output sementara masuk pola ignore. Berkas `.env.example` merupakan template. Hasil uji yang berisi bukti sintetis berada di `.cache/prompt17`.
- Inventaris raw mencocokkan SHA-256 file asli, incoming dan salinan terorganisasi untuk resumes, jobs dan matches. Masing-masing kelompok mendapat 3/3 kecocokan.
- Eksperimen historis baseline dan hybrid dipertahankan. Pemeriksaan artefak memakai pembacaan hash serta manifest, dan suite ML memakai fixture atau berkas beku.
- Instance yang dituju adalah SmartCV di `127.0.0.1:5433` dan direktori `D:\Projek CV\smartcv-ai-data`. Operasi verifikasi dan shutdown hanya berlaku pada instance ini. Chatbot lama, databasenya, dan konfigurasinya berada di luar operasi. Akses Gemini memakai adapter SmartCV dan referensi konfigurasi yang sudah ada.
- Perbandingan awal dan akhir mencakup file dataset dan model yang diindeks saat audit. Angka dan hasil lengkap dicatat pada status akhir.

[Status akhir](SMARTCV_AI_FINAL_STATUS.md) dan [database](DATABASE_INTEGRITY_AUDIT.md).
