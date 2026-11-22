# Lingkungan pengembangan SmartCV AI

Gunakan PowerShell di Windows x64 dengan Node.js 22.12.0, npm 10.9.0, dan Python 3.12.6. Jalankan bagian Python dan frontend dari root workspace.

## Python

```powershell
py -3.12 -m venv apps/api/.venv
.\apps\api\.venv\Scripts\Activate.ps1
python --version
python -m pip --version
python -m pip install -r apps/api/requirements-dev.txt
python -m pip check
```

`requirements.txt` berisi dependency produksi. `requirements-dev.txt` menyertakannya dan menambahkan pytest, pytest-cov, serta Ruff. Gunakan `python -m pip` dari virtual environment. PostgreSQL 17 dan ekstensi server `vector` akan dikonfigurasi pada tahap database. Package Python `pgvector` menyediakan integrasi sisi klien.

## Frontend dan pengujian

Gunakan `npm ci` dari checkout baru. Next.js 16.4.6 menggunakan ESLint 9.39.5, konfigurasi Next 16.3.7, dan TypeScript ESLint 8.55.0. Pin ini menjaga kompatibilitas dengan Node.js 22.12.0 karena `eslint-visitor-keys` 5.x mensyaratkan minimal Node.js 22.13 pada seri 22. npm menandai ESLint 9 sebagai versi yang sudah tidak didukung. jsdom 28.1.0 mendukung Node.js 22.12.0.

```powershell
Set-Location apps/web
$env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD = '1'
npm.cmd ci
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run test -- --passWithNoTests
npm.cmd run test:e2e -- --list --pass-with-no-tests
```

shadcn/ui diinisialisasi dengan preset Radix Nova. Konfigurasinya ada di `apps/web/components.json`. Inisialisasi menghasilkan utilitas kelas CSS dan komponen Button bawaan.

`vitest.config.mts` mengaktifkan jsdom dan matcher Testing Library. Tempatkan pengujian unit di `apps/web/tests/unit/`. Konfigurasi Playwright menargetkan Chromium, membaca pengujian dari `apps/web/tests/e2e/`, dan menggunakan server lokal di `127.0.0.1:3000` saat pengujian dijalankan. Setelah pengujian E2E tersedia, jalankan `npm.cmd exec -- playwright install chromium` dari PowerShell baru di `apps/web`, lalu `npm.cmd run test:e2e`.

## PyTorch dan embedding

Baseline Windows ini memakai wheel resmi PyTorch 2.15.0+cpu. Uji operasi tensor CPU lulus dan `torch.cuda.is_available()` menghasilkan `False`. GPU RTX 2050 memiliki VRAM 4 GB. Driver 552.27 melaporkan CUDA 12.4 dan indeks CUDA 12.4 resmi untuk Windows x64/Python 3.12 berhenti pada PyTorch 2.6.0. Rilis tersebut tercakup dalam advisori upstream. [Indeks wheel CUDA 12.4](https://download.pytorch.org/whl/cu124/torch/) · [Advisori PyTorch](https://github.com/pytorch/pytorch/security/advisories/GHSA-63cw-57p8-fm3p)

Template `.env.example` menyimpan parameter untuk integrasi embedding mendatang. `EMBEDDING_DEVICE=auto` memilih perangkat yang didukung. `EMBEDDING_BATCH_SIZE=8` menjadi nilai awal. Jika terjadi CUDA out-of-memory saat integrasi GPU, gunakan batch lebih kecil atau jalankan dengan CPU melalui opsi `EMBEDDING_CPU_FALLBACK=true`. Scaffold saat ini belum memuat model atau menjalankan embedding.

Isi kredensial hanya di `.env` lokal saat integrasi dimulai. Gunakan `DATABASE_URL` yang mengarah ke instance khusus SmartCV AI.
