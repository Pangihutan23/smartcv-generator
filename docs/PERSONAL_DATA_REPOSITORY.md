# Personal Data Repository

Repository menyimpan informasi profesional yang ditambahkan langsung oleh pemilik akun. Buka `/dashboard/repository` untuk memilih kategori, melihat detail, mencari, memfilter, menambah, mengubah, dan menghapus entri. Form hanya menampilkan field untuk kategori yang dipilih. Perubahan yang belum disimpan dilindungi oleh konfirmasi sebelum form ditutup atau halaman ditinggalkan.

## Skema

Revisi Alembic `0003_personal_repository` menambahkan 22 tabel ke database `smartcv_ai`.

| Bagian | Tabel |
|---|---|
| Karier dan pendidikan | `educations`, `work_experiences`, `internships`, `projects`, `organizations`, `committees`, `volunteering` |
| Kredensial | `certifications`, `achievements`, `publications`, `courses` |
| Skill dan bahasa | `skills`, `user_skills`, `languages`, `user_languages` |
| Bagian kustom | `custom_sections`, `custom_entries` |
| Hubungan skill | `educations_skills`, `work_experiences_skills`, `internships_skills`, `projects_skills`, `certifications_skills` |

Setiap tabel memiliki UUID, foreign key pemilik ke `users`, timestamp, dan indeks yang diawali pemilik. Field umum disimpan sebagai kolom bertipe dan daftar teks sebagai array PostgreSQL. JSONB hanya dipakai untuk `custom_entries.additional_fields`.

`skills` dan `languages` merupakan katalog per pengguna. Nama disimpan sebagaimana dimasukkan, sementara kunci pencarian dan keunikan menggunakan normalisasi Unicode NFKC, pencocokan tanpa membedakan kapital, dan normalisasi spasi. Dua akun dapat memakai nama yang sama secara independen. `user_skills` dan `user_languages` memuat detail personal dan memiliki ID stabil yang dikembalikan API. Katalog global dan integrasi ESCO atau O*NET berada di luar tahap ini.

FK komposit mengikat pemilik pada katalog skill atau bahasa, hubungan skill, dan bagian kustom. Penghapusan skill yang masih dirujuk atau bagian kustom yang masih berisi entri mengembalikan 409. Penghapusan sebuah proyek, misalnya, hanya menghapus proyek itu dan baris tautannya. Skill yang terkait tetap tersimpan.

## API

Awali semua path dengan `/api/v1` dan kirim Bearer access token. ID selalu berupa UUID.

| Endpoint | Fungsi |
|---|---|
| `GET /repository/categories` | Daftar kategori, metadata field, dan pilihan form |
| `GET /repository/summary` | Jumlah aktual tiap kategori milik akun |
| `GET /repository/search?q=...&category=projects` | Pencarian lintas kategori atau kategori tertentu, diurutkan berdasarkan waktu perubahan |
| `GET /repository/recent` | Entri terbaru akun |
| `GET /{kategori}` | List kategori dengan pagination |
| `POST /{kategori}` | Membuat entri, 201 |
| `GET /{kategori}/{id}` | Membaca detail |
| `PATCH /{kategori}/{id}` | Memperbarui field yang disertakan |
| `DELETE /{kategori}/{id}?confirm=true` | Menghapus entri setelah konfirmasi eksplisit, 204 |

Slug kategori tersedia di `GET /repository/categories` dan Swagger. Slugnya adalah `education`, `work-experiences`, `internships`, `projects`, `organizations`, `committees`, `certifications`, `achievements`, `publications`, `volunteering`, `courses`, `skills`, `languages`, `custom-sections`, dan `custom-entries`.

Endpoint list menerima `limit` 1–100, `offset`, `q`, dan `sort` dengan nilai `updated_desc`, `created_desc`, atau `title_asc`. Filter `active` berlaku pada kategori dengan status, `kind` pada kategori dengan pilihan tipe atau level, dan `section_id` pada entri kustom. Respons list, search, dan recent memakai `items`, `total`, `limit`, dan `offset`. Pencarian menggunakan parameter SQL dan memperlakukan karakter wildcard dari input sebagai teks biasa.

## Validasi dan alur CRUD

- Pengguna memilih kategori, mengisi form, dan menyimpan. TanStack Query memuat ulang daftar dan ringkasan setelah mutasi berhasil. Entri dapat dibuka untuk melihat detail, diedit sebagian, dan dihapus melalui dialog konfirmasi.
- Input wajib harus berisi nilai. Field lain dapat dikosongkan sesuai skema. Tanggal menggunakan ISO `YYYY-MM-DD`. Tanggal akhir, termasuk kedaluwarsa sertifikat, harus pada atau setelah tanggal awal. Entri berstatus current atau ongoing tidak menerima tanggal akhir.
- GPA boleh kosong. Skala defaultnya 4, dapat diatur antara 1 dan 100, dan nilai GPA harus antara 0 dan skala tersebut. Tahun pengalaman harus nonnegatif. URL hanya menerima HTTP atau HTTPS dan tanpa kredensial. Atribut tambahan dibatasi 16 KiB per entri.
- Pada kategori yang mendukung tautan skill, kirim `skill_ids` dari `GET /skills`. Nilai `[]` menghapus tautan untuk entri yang diedit. Field yang dihilangkan dalam PATCH mempertahankan tautan yang ada. Backend memvalidasi ulang field setelah menggabungkan perubahan dengan record tersimpan.
- Backend mengambil pemilik dari dependency pengguna aktif. Payload dengan `user_id` ditolak. ID entri milik akun lain menghasilkan 404, sama seperti ID yang tidak ditemukan. Insert katalog dan pemilik, perubahan data dan tautan, serta penghapusan dilakukan dalam satu transaksi sesuai operasi.

## Penggunaan lokal dan pengujian

Dari `apps/api`, gunakan venv dan jalankan `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Dari `apps/web`, jalankan `npm run dev` dan buka `http://localhost:3000/dashboard/repository`. Gunakan hostname `localhost` di browser agar cocok dengan `FRONTEND_URL` untuk refresh dan logout. Basis API frontend defaultnya `http://localhost:8000`. Override pengembangan opsional tersedia melalui `NEXT_PUBLIC_API_URL` di environment Next.js.

Frontend memakai JWT akses di memori dan refresh cookie yang sudah dikelola backend. Tes komponen memakai fixture API di proses pengujian. Integration test backend memakai PostgreSQL SmartCV AI, registrasi dan login sungguhan melalui FastAPI, lalu savepoint dan rollback agar data uji tidak tersimpan.

```powershell
# Dari apps/api setelah mengaktifkan venv
python -m pytest
python -m ruff check .
python -m compileall app
python -m alembic current

# Dari apps/web
npm run lint
npm run typecheck
npm test
npm run build
```

## Integrasi CV Builder

Untuk tahap CV Builder, gunakan pasangan slug kategori dan UUID entri untuk mengambil record yang dipilih pengguna. Satu entri dapat dirujuk oleh beberapa CV. Snapshot baru diperlukan ketika suatu versi CV harus mempertahankan kontennya setelah entri diedit atau dihapus. Tahap repository belum membuat CV, snapshot, atau workflow AI.
