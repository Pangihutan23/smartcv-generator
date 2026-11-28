# SmartCV AI Web

Workspace Next.js untuk pengelolaan profil, Personal Data Repository, pembuatan CV, dan ekspor PDF lokal.

## Pengembangan Windows

Jalankan API FastAPI SmartCV AI di port 8000 dan PostgreSQL proyek di port 5433. Lalu jalankan frontend dari direktori ini dengan Node.js 22.

```powershell
npm.cmd run dev
```

Buka [dashboard lokal](http://localhost:3000/dashboard). Setelan API publik default menggunakan `http://localhost:8000`. Gunakan origin frontend yang sudah dikonfigurasi pada backend agar cookie sesi dan CORS berfungsi.

## Asisten CV

Buka **CV Assistant** dari navigasi dashboard dan pilih satu CV tersimpan. Pilih tugas penulisan, periksa teks asli dan bukti, lalu konfirmasi perubahan yang ingin disimpan. Setelah server mengonfirmasi penyimpanan, halaman menampilkan revisi dan pratinjau yang diperbarui. **Approved edit history** menampilkan pemulihan teks dari revisi terdahulu. [Alur asisten dan pengaturan privasi](../../docs/LLM_ASSISTANT_ARCHITECTURE.md).

## Pemeriksaan

```powershell
npm.cmd test
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
```

Lihat [panduan frontend dan navigasi](../../docs/FRONTEND_UI_UX.md) untuk design system, struktur rute, serta verifikasi browser. [Panduan PDF](../../docs/PDF_EXPORT.md) menjelaskan setup Chromium untuk API.
