# Status akhir SmartCV AI — Prompt 17

Tanggal audit 28 November 2026. Status keseluruhan **terverifikasi sebagian**. Modul inti dapat digunakan lokal. Korpus validator selesai, sedangkan benchmark provider eksternal berhenti pada kuota. Audit keamanan dan aksesibilitas memiliki cakupan lokal yang dijelaskan di bawah.

## A–B. Ringkasan dan integrasi

| Modul | Bukti verifikasi |
| --- | --- |
| Authentication | Uji Argon2id, login, refresh, reuse, logout, revokasi, perubahan password dan deaktivasi. Edge menguji registrasi dan pembatasan route setelah logout. |
| Personal Data Repository | Uji CRUD, filter, kepemilikan, pemilihan entri dan snapshot. |
| Resume Parser | Uji PDF, DOCX, bukti halaman dan tabel, impor selektif dan kegagalan yang terkontrol. Edge menguji PDF dan DOCX. |
| CV Builder | Uji revisi, visibilitas, pemilihan snapshot, editor dan preview personal. |
| PDF Export | Matriks 10 render untuk lima template, ID/EN, A4/Letter, Unicode, simbol, tautan dan ekstraksi teks. |
| Baseline Matching | Registry, pemuatan model beku, evaluasi historis dan integritas hash diperiksa. |
| Hybrid Matching | Pemuatan CPU, gap, kutipan serta analisis satu atau dua CV dengan inference lokal. |
| LLM Assistant | Validator 32 skenario, browser fixture dengan consent, revisi dan pemulihan. Gemini langsung 14 respons valid dari 16 skenario tercatat. |
| Dashboard | Build Next.js, login browser, navigasi, profil, akses route dan pemeriksaan responsif. |

## C–E. Database, keamanan, dan mutu AI

- PostgreSQL 17.11 dan pgvector 0.8.6 terhubung pada cluster SmartCV port 5433. Alembic berada pada `0005_cv_assistant`. Sebanyak 42/42 foreign key dan 96/96 indeks valid. Sistem isolasi mengandalkan filter kepemilikan dan constraint terkait. [Audit database](DATABASE_INTEGRITY_AUDIT.md).
- API menolak akses tanpa sesi, lintas pemilik, revisi lama dan tipe konten eksplisit yang keliru pada reader AI. Audit npm runtime menghasilkan 0 advisori. Audit lengkap melaporkan 10 entri toolchain development yang berkaitan dengan satu advisori moderat. [Audit keamanan](SECURITY_AUDIT.md) dan [privasi](DATA_PRIVACY_AUDIT.md).
- Korpus berlabel menghasilkan 18/18 parafrasa didukung yang diterima dan 14/14 kasus yang tidak didukung yang ditahan. Sebelumnya 8/18 parafrasa valid ditahan dan 3/14 perubahan tidak didukung lolos. Gemini `gemini-flash-lite-latest` berhenti pada 429 dalam batch tercatat. [Metrik, token, serta latensi](LLM_QUALITY_EVALUATION.md).

## F–H. Matching, antarmuka dan PDF

- Hasil historis baseline dan hybrid dipertahankan. Tidak ada pelatihan atau pemilihan ulang model untuk hasil audit. [Audit matching](MATCHING_SYSTEM_AUDIT.md).
- Edge memeriksa alur utama desktop dan ponsel, serta overflow di tujuh halaman pada delapan breakpoint. Role, label, navigasi dan fokus drawer diuji. [Audit frontend](FRONTEND_FINAL_AUDIT.md) dan [laporan browser](END_TO_END_TEST_REPORT.md).
- Teks dan link pada semua hasil PDF matriks terverifikasi. Tes sebelumnya juga mencakup penomoran, page break, dan konflik revisi. [Audit render](CV_RENDERING_FINAL_AUDIT.md).

## I–J. Pengujian dan performa

| Suite | Lulus | Gagal | Dilewati |
| --- | ---: | ---: | ---: |
| Pytest backend dan ML | 196 | 0 | 7 |
| Vitest | 26 | 0 | 0 |
| Edge | 7 | 0 | 0 |

Tujuh tes yang dilewati oleh Pytest reguler membutuhkan frontend lokal dan dijalankan terpisah melalui Edge. Ruff, compileall, pip check, lint, typecheck dan build telah selesai. Waktu pemuatan dingin model hybrid tercatat sekitar 12,99 detik. Median matching hangat 75,07 ms untuk satu CV dan 95,43 ms untuk dua CV pada pengukuran lima sampel. Matriks PDF memiliki rentang sekitar 0,97–4,19 detik. [Durasi API, SQL, dan PDF](BACKEND_PERFORMANCE_AUDIT.md).

## K–M. Perubahan, temuan tersisa dan keputusan

- Perubahan utama mencakup API visibilitas item, filter snapshot, handoff Job Matching, validator bukti, redaksi sebelum pemotongan cuplikan, validasi tipe konten, layout editor, dan pengujian. [Temuan codebase](FINAL_CODEBASE_AUDIT.md).
- Sampel SHA-256 mencakup 126 file lokal dataset/model dan tiga Parquet asli. Semua 129 hash cocok antara awal dan akhir. Manifest dataset cocok 21/21 dan manifest baseline/hybrid yang diperiksa cocok. [Integritas proyek](PROJECT_INTEGRITY_REPORT.md).
- Temuan tersisa tingkat menengah mencakup kuota Gemini pada batch live dan advisori toolchain development. Pemeriksaan perimeter produksi, OCR, audit pembaca layar/kontras menyeluruh, serta generalisasi mutu AI tetap di luar hasil yang terverifikasi. Tidak ada temuan kritis atau tinggi pada hasil audit npm yang tercatat.
- Perubahan tersimpan lokal pada branch main. [Panduan pengguna](SMARTCV_AI_USER_GUIDE.md).

## N. Startup dan shutdown

Gunakan [perintah PowerShell di README](../README.md#startup-dan-shutdown). Database SmartCV memakai port 5433, FastAPI 8000 dan Next.js 3000. Pengujian startup menggunakan FastAPI lokal dan Next.js production build. Rute pengembangan tersedia dengan `npm.cmd run dev`.

## Pembaruan Prompt 18 · 2 Desember 2026

Kesiapan rilis lokal dinilai **CONDITIONALLY READY**. Audit npm setelah remediasi mencatat nol temuan pada dependency lengkap dan produksi. Live Gemini melanjutkan 21 skenario dengan JSON valid. Korpus deterministik berisi 68 skenario, termasuk replay yang menjaga atribusi tim. Audit Edge mengukur kontras dan memeriksa keyboard, landmark, dialog serta tampilan responsif. Pengujian audio screen reader dan perimeter publik tetap terbatas.

[Kesiapan rilis](SMARTCV_AI_RELEASE_READINESS.md) · [Regresi](PROMPT_18_REGRESSION_REPORT.md) · [Kendala dan hasil aksesibilitas](ACCESSIBILITY_FINAL_AUDIT.md) · [Panduan PowerShell](SMARTCV_AI_MAINTENANCE_GUIDE.md)
