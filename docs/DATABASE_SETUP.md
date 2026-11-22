# PostgreSQL lokal SmartCV AI

SmartCV AI memakai cluster PostgreSQL terpisah. Jalankan perintah di PowerShell sebagai pengguna Windows biasa.

| Pengaturan | Nilai |
|---|---|
| Server | PostgreSQL 17.11 Windows x64 |
| Binary | `D:\Projek Skripsi\.localdb\pgsql\pgsql\bin` |
| Data directory SmartCV AI | `D:\Projek CV\smartcv-ai-data` |
| Log | `D:\Projek CV\smartcv-ai-logs\postgresql.log` |
| Alamat dan port | `127.0.0.1:5433` |
| Database | `smartcv_ai` |
| Pemilik dan role aplikasi | `smartcv_app` |
| Administrasi instance | `postgres` |
| Encoding dan autentikasi | `UTF8` dan `scram-sha-256` |
| Ekstensi server | `vector` 0.8.6 |

`pg_hba.conf` pada cluster baru mengizinkan `postgres` dari `127.0.0.1` dan membatasi `smartcv_app` ke database `smartcv_ai` dari alamat yang sama. Role aplikasi memiliki hak pemilik database untuk migrasi dan tidak memiliki hak superuser, pembuatan role, pembuatan database, replikasi, atau bypass RLS. Instance dikelola secara manual dengan `pg_ctl`.

Database chatbot memakai `D:\Projek Skripsi\.localdb\data` dan port 5432. Gunakan selalu path `-D` dan port eksplisit saat mengelola instance SmartCV AI.

## Start, status, dan stop

```powershell
$pgBin = 'D:\Projek Skripsi\.localdb\pgsql\pgsql\bin'
$smartcvData = 'D:\Projek CV\smartcv-ai-data'
$smartcvLog = 'D:\Projek CV\smartcv-ai-logs\postgresql.log'

& (Join-Path $pgBin 'pg_ctl.exe') -D $smartcvData -l $smartcvLog -w -t 60 start
& (Join-Path $pgBin 'pg_ctl.exe') status -D $smartcvData
& (Join-Path $pgBin 'pg_isready.exe') -h 127.0.0.1 -p 5433 -d smartcv_ai -U smartcv_app
```

Untuk menghentikan instance SmartCV AI dari PowerShell yang sama, gunakan perintah berikut.

```powershell
& (Join-Path $pgBin 'pg_ctl.exe') -D $smartcvData -m fast -w -t 60 stop
```

## Konfigurasi koneksi aplikasi

Salin `.env.example` ke `.env` pada root `D:\Projek CV\smartcv-ai` bila file lokal belum ada. Buka `.env` di editor dan isi `DATABASE_URL` dengan format berikut. Ganti `PASSWORD` dengan password `smartcv_app` yang sudah di-URL-encode.

```dotenv
DATABASE_URL=postgresql+psycopg://smartcv_app:PASSWORD@127.0.0.1:5433/smartcv_ai
```

Encode hanya komponen password. Misalnya, `@` menjadi `%40`, `:` menjadi `%3A`, `#` menjadi `%23`, `%` menjadi `%25`, dan spasi menjadi `%20`. `.env` dikecualikan oleh Git. Masukkan password administratif dan aplikasi melalui prompt interaktif. Untuk mengganti password aplikasi, login sebagai `postgres` ke instance 5433 dan jalankan `\password smartcv_app`. [Dokumentasi psql](https://www.postgresql.org/docs/17/app-psql.html)

## Uji koneksi

Dari PowerShell dengan variabel `$pgBin` di atas, uji dengan akun aplikasi. Ketik password pada prompt `psql`.

```powershell
& (Join-Path $pgBin 'psql.exe') -X -h 127.0.0.1 -p 5433 -U smartcv_app -d smartcv_ai -W -v ON_ERROR_STOP=1
```

```sql
SELECT 1;
SELECT extversion FROM pg_extension WHERE extname = 'vector';
SELECT '[1,2,3]'::vector;
SELECT '[1,2,3]'::vector <=> '[1,2,4]'::vector;
```

Hasil yang diharapkan adalah `1`, versi `0.8.6`, vektor `[1,2,3]`, serta jarak kosinus sekitar `0.008539866`.

Skrip Python meminta password tanpa gema. Skrip memeriksa koneksi baca saja melalui Psycopg 3 dan SQLAlchemy, termasuk identitas instance, hak role, versi ekstensi, adaptor pgvector, dan hasil jarak kosinus. Jalankan dari root proyek.

```powershell
& .\apps\api\.venv\Scripts\python.exe -B .\scripts\verify_postgres.py
```

## Troubleshooting dan keamanan

| Gejala | Pemeriksaan |
|---|---|
| Port 5433 sudah digunakan | Identifikasi pemilik listener dengan `Get-NetTCPConnection -LocalPort 5433 -State Listen`. Tunda start selama port masih digunakan. |
| `pg_isready` melaporkan `no response` | Periksa status dengan `pg_ctl` dan baca `D:\Projek CV\smartcv-ai-logs\postgresql.log`. Untuk cluster yang sudah diinisialisasi, gunakan `pg_ctl start` dengan data directory SmartCV AI. |
| `password authentication failed` | Pastikan targetnya `127.0.0.1:5433`, akun `smartcv_app`, dan database `smartcv_ai`. Saat memakai URI, cek encoding komponen password. |
| `extension "vector" is not available` atau DLL gagal dimuat | Periksa `vector.control`, `vector--0.8.6.sql`, dan `vector.dll` pada direktori `--sharedir` dan `--pkglibdir` dari binary yang sama. Kecocokan awal diverifikasi melalui versi dan arsitektur x64, kemudian melalui operasi SQL. [Dokumentasi pgvector](https://github.com/pgvector/pgvector/tree/v0.8.6) |
| Direktori data sudah berisi file | Periksa `PG_VERSION` dan `pg_ctl status` untuk direktori yang tepat. `initdb` hanya untuk direktori target baru atau kosong. |
