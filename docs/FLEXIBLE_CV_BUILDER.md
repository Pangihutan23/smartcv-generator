# Flexible CV Builder

SmartCV AI menyimpan beberapa CV per akun. Pengguna memilih section, memilih entri Personal Data Repository, atau menulis konten sendiri. CV baru dimulai sebagai draf dengan section kosong. Opsi untuk menyalin nama dan email akun tersedia saat pembuatan. Data itu tampil setelah pengguna menambahkan dan menampilkan section informasi pribadi.

## Menjalankan secara lokal

Gunakan PostgreSQL SmartCV AI di `127.0.0.1:5433`, backend di `http://localhost:8000`, dan web di `http://localhost:3000`. Dari root proyek, buka dua terminal PowerShell.

```powershell
Set-Location apps/api
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location apps/web
npm.cmd run dev
```

Buka [dashboard CV](http://localhost:3000/dashboard/cvs) dan masuk dengan akun SmartCV AI. Gunakan `localhost` untuk web dan API browser agar konfigurasi CORS dan cookie sesi sesuai.

## Jenis, bahasa, dan template

Jenis CV menyatakan tujuan dokumen. Pilihannya adalah General CV, ATS-Friendly Resume, Professional Resume, Academic CV, Internship CV, Entry-Level CV, Creative Resume, Technical Resume, Research CV, dan Custom CV. Pengguna bebas memasangkan jenis CV dengan template apa pun.

Bahasa `id` dan `en` menentukan judul bawaan section saat ditambahkan, format tanggal dan angka, serta label yang dirender oleh preview. Teks yang ditulis atau dipilih pengguna dipertahankan.

| Template | Key | Tata letak |
| --- | --- | --- |
| Modern Professional | `modern-professional` | Satu kolom, aksen teal, garis pada judul |
| Minimalist ATS | `minimalist-ats` | Satu kolom, heading konvensional, urutan baca linear |
| Classic Professional | `classic-professional` | Serif, informasi pribadi terpusat, garis ganda |
| Academic | `academic` | Serif, jarak antarbagian lebih luas, heading bernomor |
| Creative Modern | `creative-modern` | Aksen ungu, dua kolom, informasi pribadi selebar halaman |

Registry `app/core/cv_templates.py` menerbitkan definisi dari satu tempat. Versi awal kelima template adalah `1`. Setiap definisi memuat key, versi, nama, deskripsi, gaya, ukuran halaman, kolom, tipografi, jarak, palet warna, perlakuan heading, section yang didukung, dan konfigurasi thumbnail. CV menyimpan pasangan key dan versi. Tambahkan versi registry ketika mengubah desain yang sudah dipakai agar CV lama tetap merujuk ke versi yang dipilih pengguna. Template Minimalist ATS mengikuti struktur konvensional. Hasil pemindaian bergantung pada sistem ATS yang digunakan.

## Skema PostgreSQL

Migration `0004_cv_builder` menambahkan tiga tabel setelah `0003_personal_repository`.

| Tabel | Data |
| --- | --- |
| `cvs` | UUID, pemilik, metadata, bahasa, status, key dan versi template, snapshot informasi pribadi JSONB, revisi, waktu pembuatan dan penyimpanan |
| `cv_sections` | UUID, CV dan pemilik, key, tipe, judul, visibilitas, urutan, pengaturan JSONB, waktu pembuatan dan perubahan |
| `cv_section_items` | UUID, section, CV dan pemilik, tipe item, referensi sumber opsional, snapshot JSONB, display override JSONB, urutan dan waktu |

Foreign key komposit mengikat setiap section ke pasangan pemilik–CV dan setiap item ke kombinasi pemilik–CV–section. Cascade mengikuti rantai dokumen tersebut. Referensi sumber polymorphic diverifikasi melalui query repository berskop pemilik sebelum disimpan. Penyimpanan snapshot berdiri sendiri sehingga penghapusan sumber tidak memengaruhi CV.

## Section, picker, dan preview

- Tipe section meliputi `personal`, `summary`, `repository`, `custom`, dan `manual`. Judul, visibilitas, dan urutan diatur pada setiap CV. Ringkasan profesional dapat menampung satu item yang ditulis pengguna.
- Picker mendukung pendidikan, pengalaman kerja, magang, proyek, organisasi, kepanitiaan, sertifikasi, pencapaian, publikasi, volunteering, kursus, skill, bahasa, dan entri kustom. Filter, hasil pencarian, detail, dan pagination memakai API berskop akun. Pilihan dapat dipertahankan saat berpindah halaman atau mengganti pencarian. Tombol **Add selected content** mengirim ID yang dipilih dalam satu transaksi.
- Snapshot menyimpan judul, subjudul, teks, field terstruktur, dan nama skill yang terkait jika tersedia. API menyusun snapshot dari sumber yang diotorisasi. Display override menyimpan perubahan presentasi secara terpisah dan dapat menyembunyikan field tertentu. Menghapus item dari CV hanya menghapus item tersebut.
- Perintah **Refresh from Repository** membandingkan snapshot lama dengan sumber terbaru. Konfirmasi mengirim digest SHA-256 dari versi pembanding dan revisi CV. Apabila sumber berubah selama proses konfirmasi, pengguna harus meminta perbandingan ulang. Jika sumber sudah hilang, API mengembalikan status `missing` dan snapshot tetap tampil.
- Duplikasi menyalin metadata, informasi pribadi, template, section, item, urutan, visibilitas dan override ke CV draf baru dengan UUID baru pada seluruh hierarki. Arsip dapat dikembalikan menjadi draf. Penghapusan permanen memerlukan konfirmasi.
- Renderer HTML/CSS memakai dokumen yang sudah diterima dari API. Preview menyaring section tersembunyi, menerapkan override, dan hanya memakai snapshot yang ada di CV. Pemilihan template mengubah presentasi dokumen. Zoom tersedia di panel preview.

## API v1

Semua rute memerlukan bearer token dari sesi autentikasi. Rute berikut ditulis relatif terhadap `/api/v1`.

| Metode | Rute | Fungsi |
| --- | --- | --- |
| GET | `/cv-templates` | Registry template, jenis CV, bahasa, preset section, kategori picker |
| POST, GET | `/cvs` | Pembuatan CV dan daftar dengan filter `status` serta `search` |
| GET, PATCH, DELETE | `/cvs/{cv_id}` | Detail, metadata/status, dan penghapusan permanen |
| POST | `/cvs/{cv_id}/duplicate` | Salin CV sebagai draf |
| GET | `/cvs/{cv_id}/preview` | Dokumen untuk preview dengan section yang terlihat |
| PATCH | `/cvs/{cv_id}/personal-details` | Simpan snapshot informasi pribadi |
| POST | `/cvs/{cv_id}/sections` | Tambah section berdasarkan preset |
| PATCH, DELETE | `/cvs/{cv_id}/sections/{section_id}` | Ubah judul/visibilitas atau hapus section |
| PUT | `/cvs/{cv_id}/sections/reorder` | Simpan daftar UUID section dalam urutan pilihan |
| GET | `/cvs/{cv_id}/available-content` | Picker dengan `category`, `search`, `limit`, dan `offset` |
| GET | `/cvs/{cv_id}/available-content/{category}/{source_id}` | Preview detail entri repository |
| POST | `/cvs/{cv_id}/sections/{section_id}/items` | Tambah item manual atau batch sumber yang dipilih |
| PATCH, DELETE | `/cvs/{cv_id}/items/{item_id}` | Mutasi item manual atau override, serta penghapusan |
| PUT | `/cvs/{cv_id}/sections/{section_id}/items/reorder` | Simpan urutan item dalam section |
| POST | `/cvs/{cv_id}/items/{item_id}/refresh` | Bandingkan atau terapkan pembaruan snapshot |

Mutasi CV yang sudah ada mengirim `expected_revision` pada body. Penghapusan mengirim `expected_revision` dan `confirm=true` pada query string. Setiap mutasi mengunci baris CV dalam transaksi. Revisi usang menghasilkan HTTP 409. UUID milik akun lain atau di luar CV yang diminta menghasilkan HTTP 404. `user_id` diperoleh dari sesi. Body dengan atribut di luar kontrak ditolak.

## Frontend, autosave, dan pengujian

Dashboard berada di `/dashboard/cvs` dan editor di `/dashboard/cvs/[cvId]/edit`. Editor menggunakan tiga panel di desktop dan tombol pergantian panel di mobile. TanStack Query mengelola data dan mutasi API. React Hook Form dan Zod menangani validasi draft. dnd-kit menyediakan reorder dengan pointer dan keyboard, disertai tombol naik/turun. Urutan dan perubahan preview mengikuti respons server.

Autosave menunggu 650 ms setelah perubahan teks. Status penyimpanan berubah ke **Saved** setelah respons sukses. Jika ada kegagalan, nilai draft tetap tersedia. Jika server mendeteksi konflik revisi, pengguna dapat memeriksa atau menyalin input, menutup draft dengan konfirmasi, lalu memuat ulang CV. Editor memperingatkan pengguna pada navigasi saat draft belum tersimpan atau permintaan simpan masih berlangsung.

Pengujian integrasi mencakup autentikasi, pembuatan entri dan CV, pilihan tunggal dan batch, isolasi pemilik, perubahan repository, konfirmasi refresh, duplikasi, pengarsipan, dan penghapusan. Fixture PostgreSQL memakai transaksi luar dengan rollback. Vitest mencakup dashboard, picker, preview, pengurutan, perubahan template, autosave, peringatan draft, dan konflik.

```powershell
# apps/api
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m compileall -q app alembic tests
.\.venv\Scripts\python.exe -m alembic current
# apps/web
npm.cmd test
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
```

## Integrasi PDF pada tahap berikutnya

Renderer PDF dapat memakai kontrak preview, snapshot, urutan section, dan pasangan key–versi yang sama. Preview saat ini menggunakan proporsi halaman A4 pada HTML/CSS. Paginasi, pengukuran overflow per halaman, dan ekspor ditangani pada tahap PDF.

