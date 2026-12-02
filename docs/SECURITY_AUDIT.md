# Audit keamanan lokal

Cakupan 28 November 2026 mencakup source review dan verifikasi pertahanan dengan fixture sintetis, pada SmartCV lokal.

| Area | Bukti yang diperiksa | Risiko tersisa |
| --- | --- | --- |
| Login dan password | Argon2id, JWT HS256 dengan access token 15 menit, refresh 30 hari, login gagal generik, rotasi dan reuse refresh, revokasi sesi, perubahan password serta deaktivasi. | Pemulihan password publik belum memiliki kanal pengiriman. Perimeter produksi dan pengendalian volume login belum dievaluasi. |
| Cookie dan browser | HttpOnly, SameSite, Secure sesuai lingkungan, jalur cookie auth, allow-list origin CORS, pemeriksaan origin untuk refresh dan logout. | Mode HTTP loopback sengaja memakai konfigurasi development. Uji ini tidak mencakup reverse proxy atau HTTPS publik. |
| Otorisasi dan penyimpanan | Dependency sesi aktif, kepemilikan CV dan entri, revisi, gabungan FK hierarki CV, query terparameterisasi. | Koneksi role aplikasi sendiri memiliki akses data lintas baris karena RLS belum diterapkan. |
| Unggahan | Batas ukuran dan waktu, pemeriksaan signature, DOCX arsip/XML, parser subprocess, pembatasan halaman. | OCR tidak tersedia. Uji terbatas pada fixture dan matriks batas yang direkam. |
| Render | HTML memakai escape, validasi tautan, sandbox iframe, CSP preview dan pemeriksaan link PDF. | Tidak dilakukan pengembangan payload eksploit atau uji intrusi. |
| Gemini | Pemisahan system instruction dan data, adapter tanpa tool akses database, validasi kutipan, consent, ukuran body, timeout, redaksi dan sanitasi error. | Instruksi yang berada di data masih dapat memengaruhi kualitas jawaban. Model tidak memiliki akses ke rahasia konfigurasi atau data pengguna lain. |
| Dependensi web | Audit runtime `npm audit --omit=dev` melaporkan 0. Audit lengkap melaporkan 10 entri moderat pada pohon development dari satu advisori minimatch, 0 tinggi dan 0 kritis. | Resolusi perlu memeriksa kompatibilitas versi toolchain dan mengulang lint/build. [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) |

Pemeriksaan nilai kredensial yang diketahui tidak menemukan kecocokan pada 1.079 file yang dipindai atau pada arsip tiga commit Git. Riwayat tidak memuat path `.env` privat. Cakupan lokal ini meliputi source yang dilacak, bundle dan log uji. Saat satu tes Edge gagal, trace Playwright memuat token milik fixture sintetis. Teardown tes kini menunggu request selesai sebelum browser ditutup. [Audit privasi](DATA_PRIVACY_AUDIT.md) dan [desain autentikasi](AUTHENTICATION_DESIGN.md).
