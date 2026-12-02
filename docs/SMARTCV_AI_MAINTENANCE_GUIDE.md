# Panduan pemeliharaan SmartCV AI

Jalankan dari Windows PowerShell. Siapkan Node.js 22, Python 3.12, PostgreSQL 17 dan ekstensi pgvector pada cluster SmartCV. Gunakan konfigurasi lokal `.env` dan masukkan password melalui prompt interaktif. [Database lokal](DATABASE_SETUP.md)

## Instalasi

```powershell
Set-Location 'D:\Projek CV\smartcv-ai\apps\api'
py -3.12 -m venv .venv
& './.venv/Scripts/python.exe' -m pip install -r requirements-dev.txt
Set-Location 'D:\Projek CV\smartcv-ai\apps\web'
npm.cmd ci
```

Gunakan perintah instalasi pada checkout baru. Pada checkout aktif, periksa `pip check` dan `npm.cmd ls --depth=0` sebelum mengubah dependency. Buat `.env` dari `.env.example` hanya jika belum ada dan isi nilainya melalui editor lokal.

## Startup

Terminal PostgreSQL.

```powershell
$pgBin = 'D:\Projek Skripsi\.localdb\pgsql\pgsql\bin'
$smartcvData = 'D:\Projek CV\smartcv-ai-data'
$smartcvLog = 'D:\Projek CV\smartcv-ai-logs\postgresql.log'
& (Join-Path $pgBin 'pg_ctl.exe') -D $smartcvData -l $smartcvLog -w -t 60 start
& (Join-Path $pgBin 'pg_isready.exe') -h 127.0.0.1 -p 5433 -d smartcv_ai -U smartcv_app
```

Terminal FastAPI.

```powershell
Set-Location 'D:\Projek CV\smartcv-ai\apps\api'
& './.venv/Scripts/python.exe' -m alembic current
& './.venv/Scripts/python.exe' -m alembic check
& './.venv/Scripts/python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Revisi audit adalah `0005_cv_assistant`. Bila revisi checkout dan database berbeda, telaah skrip migrasi dan buat backup sebelum menjalankan `alembic upgrade head` untuk cluster SmartCV.

Terminal frontend.

```powershell
Set-Location 'D:\Projek CV\smartcv-ai\apps\web'
npm.cmd run dev -- --hostname 127.0.0.1 --port 3000
```

Untuk menguji build produksi lokal, jalankan `npm.cmd run build` dan `npm.cmd run start -- --hostname 127.0.0.1 --port 3000` di terminal frontend. Buka [Dashboard](http://localhost:3000/dashboard), [health readiness](http://127.0.0.1:8000/health/ready) dan [status pgvector](http://127.0.0.1:8000/api/v1/health/vector).

## Shutdown

Tekan Ctrl+C di terminal frontend lalu di terminal FastAPI. Setelah kedua proses selesai, jalankan perintah berikut di terminal PostgreSQL.

```powershell
& (Join-Path $pgBin 'pg_ctl.exe') -D $smartcvData -m smart -w -t 60 stop
& (Join-Path $pgBin 'pg_ctl.exe') status -D $smartcvData
Get-NetTCPConnection -State Listen -LocalPort 5433,8000,3000 -ErrorAction SilentlyContinue
```

Apabila `smart` masih menunggu, tutup sesi psql atau koneksi aplikasi yang tersisa, lalu periksa status. Gunakan `-m fast` hanya saat perlu mengakhiri koneksi SmartCV yang tersisa dengan rollback.

## Pengujian dan troubleshooting

```powershell
Set-Location 'D:\Projek CV\smartcv-ai\apps\api'
& './.venv/Scripts/python.exe' -m pytest tests
& './.venv/Scripts/python.exe' -m ruff check app alembic tests ../ml ../../scripts
$env:SMARTCV_RESUME_BROWSER_URL = 'http://localhost:3000'
& './.venv/Scripts/python.exe' -m pytest tests/integration/test_final_browser.py tests/integration/test_resume_browser.py tests/integration/test_hybrid_browser.py tests/integration/test_assistant_browser.py
Remove-Item Env:SMARTCV_RESUME_BROWSER_URL
Set-Location '../..'
& './apps/api/.venv/Scripts/python.exe' -m pytest apps/ml/tests
Set-Location 'apps/web'
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run test -- --maxWorkers=1
npm.cmd run build
npm.cmd audit --omit=dev
npm.cmd audit
```

Tes Edge memakai frontend yang sudah berjalan dan API fixture pada transaksi PostgreSQL rollback. Untuk verifikasi pgvector memakai role aplikasi, jalankan dari root `& './apps/api/.venv/Scripts/python.exe' -B './scripts/verify_postgres.py'`, lalu masukkan password melalui prompt. Untuk log PostgreSQL, gunakan `Get-Content -LiteralPath $smartcvLog -Tail 60`. Terminal FastAPI dan Next.js menunjukkan log proses masing-masing. Saat menyalin laporan, hapus token, password, nama akun, dan isi CV dari cuplikan.

| Gejala | Pemeriksaan |
|---|---|
| API readiness gagal | Periksa listener 5433, target `smartcv_ai`, dan pgvector sebelum mengubah konfigurasi |
| Login atau refresh bermasalah | Pastikan browser memakai `http://localhost:3000` dan origin di konfigurasi cocok |
| Live preview kosong | Periksa apakah bagian yang sesuai sudah ditambahkan, berisi data, dan visibilitasnya aktif. Untuk detail pribadi, tambahkan bagian Personal details |
| Provider 429 | Tunggu sesuai pesan atau reset kuota. Periksa dashboard kuota provider sebelum mencoba lagi |
| Build atau Vitest lambat | Jalankan build dan tes secara bergantian. Gunakan satu worker untuk Vitest pada mesin ini |

Tinjau advisori dan rentang Node sebelum memperbarui dependency. Gunakan audit produksi terpisah, telaah diff lockfile dan jalankan lint, typecheck, Vitest dan build. Gunakan `pip check` serta suite Python setelah perubahan Python. Periksa ulang hash dataset dan model dari `datasets/metadata/dataset_manifest.json`, `dataset_inventory.csv` dan manifest model beku. Simpan salinan baru dengan nama terpisah jika mengubah pipeline.

## Backup dan uji pemulihan

Gunakan direktori backup privat di luar repo. Simpan file hasil dump dengan akses terbatas karena dapat berisi CV. Gunakan pengguna aplikasi untuk membaca database SmartCV dan role `postgres` hanya untuk membuat serta mengisi database pemulihan baru pada port 5433.

```powershell
$backupRoot = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'SmartCV-Backups'
New-Item -ItemType Directory -Force -Path $backupRoot | Out-Null
$dump = Join-Path $backupRoot ('smartcv-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.dump')
& (Join-Path $pgBin 'pg_dump.exe') -h 127.0.0.1 -p 5433 -U smartcv_app -W -Fc -f $dump smartcv_ai
if ($LASTEXITCODE -ne 0) { throw 'Backup SmartCV gagal.' }
& (Join-Path $pgBin 'pg_restore.exe') --list $dump
Get-FileHash -LiteralPath $dump -Algorithm SHA256
```

Untuk menguji pemulihan, gunakan database kosong dengan nama unik. Versi PostgreSQL 17 dan berkas ekstensi vector harus tersedia pada instance tujuan. Perintah berikut tidak membersihkan database yang sudah ada.

```powershell
$restoreDb = 'smartcv_restore_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
& (Join-Path $pgBin 'createdb.exe') -h 127.0.0.1 -p 5433 -U postgres -W -T template0 $restoreDb
if ($LASTEXITCODE -ne 0) { throw 'Database pemulihan baru gagal dibuat.' }
& (Join-Path $pgBin 'pg_restore.exe') -h 127.0.0.1 -p 5433 -U postgres -W -d $restoreDb --exit-on-error --single-transaction --no-owner --no-privileges $dump
if ($LASTEXITCODE -ne 0) { throw 'Pemulihan uji gagal.' }
& (Join-Path $pgBin 'psql.exe') -X -h 127.0.0.1 -p 5433 -U postgres -W -d $restoreDb -c "SELECT version_num FROM alembic_version; SELECT extversion FROM pg_extension WHERE extname='vector';"
```

Bandingkan jumlah baris yang diperlukan dan file hash dengan catatan backup. Penggantian database aplikasi merupakan operasi terpisah yang perlu persetujuan dan verifikasi, karena konfigurasi SmartCV sengaja mengunci nama database aktif ke `smartcv_ai`.
