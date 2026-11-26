# Ekspor PDF SmartCV AI

Klik **Download PDF** di editor CV. Ekspor memakai revisi yang selesai tersimpan, serta snapshot dan pilihan pengguna yang sama dengan preview. Opsi ekspor berlaku untuk satu permintaan dan tidak mengubah CV.

## Menyiapkan Playwright di Windows

Jalankan dari folder `apps/api` dengan virtual environment proyek yang sudah dibuat.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright==1.65.2
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m playwright install --list
```

Playwright Python memasang build Chromium yang kompatibel di `%LOCALAPPDATA%\ms-playwright` secara default. Gunakan lokasi cache di luar Git jika mengatur `PLAYWRIGHT_BROWSERS_PATH`. Jalankan proses API dengan akun Windows yang dapat membaca cache tersebut. Paket `@playwright/test` di frontend digunakan untuk pengujian browser.

## Arsitektur dan alur rendering

1. `app/services/pdf_export_service.py` memeriksa kepemilikan CV, revisi, template terdaftar, dan ukuran snapshot. Layanan mengambil section yang terlihat dan melepas lock baca setelah snapshot dimuat.
2. `app/rendering/document_builder.py` membentuk `CVRenderDocument` dari snapshot CV. Struktur menyimpan bahasa, identitas, key dan versi template, serta section dan item dalam urutan tersimpan. Display override diterapkan pada salinan render. Section kosong disaring.
3. `app/core/cv_templates.py` adalah registry yang juga diterbitkan melalui `/api/v1/cv-templates`. Lima template versi 1 adalah Modern Professional, Minimalist ATS, Classic Professional, Academic, dan Creative Modern. Registry menentukan tipografi, ukuran, palet, grid, dan margin cetak.
4. `app/rendering/html_renderer.py` memakai Jinja2 dan template di `app/rendering/templates`. Preview editor menampilkan HTML yang sama dalam iframe sandbox. Preview merespons perubahan setelah server mengonfirmasi autosave. Pemilih template dapat mencoba versi template lain untuk revisi yang sama.
5. `app/rendering/pdf_renderer.py` mencetak HTML secara lokal melalui Playwright Python dan Chromium. CSS `@page` mengatur ukuran dan margin. CSS print menjaga heading dekat kontennya dan membolehkan item panjang mengalir melintasi halaman.
6. pypdf menambahkan judul, pembuat, produsen, jenis CV sebagai subjek, dan nama penulis saat section identitas terlihat. API mengirim bytes PDF langsung. Suite pengujian membuka dan memvalidasi bytes tersebut dengan PyMuPDF.

Preview HTML bersifat kontinu dan responsif. Pemisah halaman, nomor halaman, dan header berulang mengikuti pengaturan ekspor ketika Chromium mencetak PDF. Huruf dan simbol mengikuti font lokal seperti Arial, Georgia, dan Segoe UI beserta fallback sistem. Cakupan aksara bergantung pada font yang tersedia.

## API

Kedua endpoint memerlukan bearer token. Semua permintaan membaca snapshot milik akun yang sedang login.

| Metode | Rute | Hasil |
| --- | --- | --- |
| GET | `/api/v1/cvs/{cv_id}/render/html` | HTML preview. Query opsional `expected_revision`, serta pasangan `template_key` dan `template_version` untuk mencoba template. |
| POST | `/api/v1/cvs/{cv_id}/export/pdf` | PDF dengan `Content-Type: application/pdf` dan `Content-Disposition: attachment`. |

Endpoint JSON `GET /api/v1/cvs/{cv_id}/preview` tetap tersedia untuk klien CV Builder. Editor meminta HTML khusus ketika perlu merender dokumen.

Contoh body ekspor.

```json
{
  "page_size": "A4",
  "include_page_numbers": true,
  "include_header": false,
  "print_background": true,
  "margins": { "top": 15, "right": 15, "bottom": 15, "left": 15 },
  "expected_revision": 5
}
```

- `page_size` menerima **A4** (210 × 297 mm, default) dan **Letter** (215,9 × 279,4 mm). Keduanya portrait.
- Margin opsional per sisi menerima bilangan bulat 12–28 mm. Sisi yang tidak diisi memakai nilai template. Dialog editor menyediakan preset default, compact, dan wide.
- Nomor halaman aktif secara default. Chromium menghitung jumlah halaman dan menampilkan `Halaman x dari y` atau `Page x of y`. Area header dan footer memakai margin agar terpisah dari konten.
- Header dapat mengulang judul CV pada template yang mendukung. Minimalist ATS memakai struktur satu kolom dengan heading teks.
- Dialog dapat mencetak atau menyembunyikan warna latar. UI menunggu revisi tersimpan dan menyertakan `expected_revision` pada permintaan PDF.

## Keamanan dan batas sumber daya

Jinja2 melakukan autoescaping. CSP memblokir script dan resource, sedangkan Chromium memakai sandbox, JavaScript nonaktif, konteks offline, dan intersepsi request. Hanya tautan HTTP, HTTPS, dan mailto yang menjadi link. Tautan tidak dibuka saat render. Chromium menerima daftar variabel sistem yang diperlukan, tanpa konfigurasi database atau token API.

Satu ekspor berjalan per proses API. Render memiliki batas waktu 25 detik dengan jendela penutupan browser. Batas awal dokumen adalah 750 item terlihat dan 640 KiB gabungan JSON snapshot serta override item. HTML dibatasi 1 MiB, PDF 60 halaman dan 12 MiB. CV yang melebihi batas menerima 413. Browser, page, dan konteks dimiliki satu permintaan. Mode ini menutup Chromium setelah setiap ekspor. Hasil PDF tidak memerlukan tabel baru atau penyimpanan permanen.

## Pemeriksaan dan troubleshooting

```powershell
# apps/api
.\.venv\Scripts\python.exe -m pytest tests/unit/test_pdf_rendering.py tests/integration/test_pdf_export.py
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m compileall -q app alembic tests
.\.venv\Scripts\python.exe -m alembic current
```

| Gejala | Pemeriksaan |
| --- | --- |
| 401 atau 404 | Periksa sesi akun dan apakah CV aktif milik akun tersebut. |
| 409 | Muat ulang CV dan tinjau perubahan dari tab lain sebelum mengekspor. |
| 422 | Pastikan ada konten terlihat dan pengaturan valid. |
| 503 | Periksa apakah render lain masih berjalan, lalu periksa Playwright dan Chromium dari virtual environment API. |
| 504 | Coba lagi setelah render sebelumnya selesai. Periksa detail teknis di log backend. |

Log mencatat jenis kegagalan dan lokasi kode. Data CV dan kredensial tetap berada di proses pengembangan lokal. [Dokumentasi Playwright Python](https://playwright.dev/python/docs/browsers)
