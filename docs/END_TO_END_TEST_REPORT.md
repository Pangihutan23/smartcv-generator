# Laporan pengujian end-to-end

Edge diluncurkan melalui Playwright yang sudah tersedia. Pengujian akhir mencatat 7 lulus, 0 gagal, dan 0 dilewati. Next.js berjalan pada build produksi di port 3000. FastAPI normal di port 8000 mencapai HTTP 200 pada readiness dan HTTP 401 pada route terlindungi tanpa sesi. Untuk interaksi browser yang menulis data, rute API diarahkan ke instance aplikasi dengan koneksi fixture yang di-rollback. Semua identitas dan dokumen adalah sintetis.

| Alur browser | Verifikasi |
| --- | --- |
| Workspace | Registrasi, dashboard, penyimpanan perubahan profil, navigasi repository, editor, drawer ponsel dengan Escape dan pemulihan fokus, logout, serta login kembali diwajibkan pada route terlindungi. |
| Resume Parser | PDF desktop dan DOCX ponsel. Unggah, tampilkan bukti, pemilihan hasil, konfirmasi dan verifikasi repository. |
| CV Builder | Pembuatan CV, penambahan bagian Personal details, dan perubahan dari preview kosong menjadi preview berisi informasi sintetis. |
| Job Matching | Inference lokal nyata untuk satu CV dan perbandingan dua CV. Uji mencakup skor, bukti, skill gap, serta navigasi Tailor this CV dengan masukan pekerjaan yang diteruskan dan tombol generasi masih nonaktif. |
| CV Assistant | Provider fixture, consent, perbandingan teks, batal, persetujuan, revisi baru, pratinjau, dan pemulihan di desktop serta ponsel. |
| PDF | Browser mengunduh dan membuka A4 serta Letter dari revisi tersimpan. Matriks API mencakup lima template. |

Untuk alur yang lebih rinci, suite integrasi API memeriksa lifecycle sesi, password, repo CRUD, pemilihan snapshot, pengurutan, visibilitas, format PDF dan konflik revisi. Sebagian rincian diuji langsung pada layer API. Uji Gemini live berada di [evaluasi AI](LLM_QUALITY_EVALUATION.md).

Artefak screenshot sintetis berada di `.cache/prompt17` dan diabaikan Git. Nama file yang direkam adalah `cv-editor-1440.png`, `assistant-390.png`, dan `assistant-1440.png`. Lihat juga [audit frontend](FRONTEND_FINAL_AUDIT.md).

```powershell
$env:SMARTCV_RESUME_BROWSER_URL = 'http://localhost:3000'
Set-Location 'D:\Projek CV\smartcv-ai\apps\api'
.\.venv\Scripts\python.exe -m pytest -q tests/integration/test_resume_browser.py tests/integration/test_hybrid_browser.py tests/integration/test_assistant_browser.py tests/integration/test_final_browser.py
```
