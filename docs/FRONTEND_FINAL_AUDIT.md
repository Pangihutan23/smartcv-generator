# Audit akhir frontend dan aksesibilitas

Workspace diperiksa di Edge pada build produksi lokal. Route dashboard, repository, daftar dan editor CV, profil, settings, Resume Parser, Job Matching, dan CV Assistant dikunjungi menggunakan akun sintetis. Tujuh halaman workspace selain dashboard dan editor dinamis diperiksa untuk overflow pada lebar 360, 390, 430, 768, 1024, 1280, 1440 dan 1920 px. Uji fitur terpisah menjalankan parser, matching dan asisten pada desktop dan ponsel.

Pengujian browser memeriksa role dan label form, drawer ponsel, penutupan dengan Escape serta pemulihan fokus. Elemen status dan alert diinspeksi pada source dan dites melalui unit/UI. Audit ini belum mencakup semua kombinasi zoom, pemeriksaan kontras menyeluruh atau sesi dengan pembaca layar tertentu.

- Layout CV merender pembungkus `display: contents` agar segmen memiliki markup. Validasi Instant Navigation dipertahankan. Build menghasilkan shell parsial untuk editor dinamis. Pengujian produksi memverifikasi navigasi dan render editor. Pembuktian perilaku Instant Insights keseluruhan dalam mode dev tidak termasuk hasil build produksi.
- UI menampilkan petunjuk Personal details yang tersimpan tetapi belum ditambahkan ke Sections. Pemilik CV memilih bagian secara eksplisit supaya preview berubah.
- Data lowongan untuk **Tailor this CV** dibawa melalui cache sesi dan dibuang saat dibuka. Link tidak memuat isi lowongan. Sesi yang selesai menghapus cache workspace. Assistant memvalidasi ulang sebelum memproses.
- React Query sudah membagi katalog, daftar, detail, dan preview berbasis revisi. Data dokumen tidak diprefetch secara publik. Belum ditemukan dasar pengukuran untuk memperpanjang cache pribadi lebih jauh.

| Pengukuran | Hasil |
| --- | ---: |
| Build Next.js, berkas JavaScript statis | 25 berkas, 1.159.250 B |
| Build Next.js, berkas CSS statis | 6 berkas, 73.731 B |
| Empat navigasi Edge ke dashboard, DOMContentLoaded | Median 85 ms, rentang 66–681 ms |
| Total encoded body JavaScript pada navigasi yang sama | 261.727 B |
| Working set proses Next.js saat startup terakhir | 75.280.384 B |

Total build mencakup kode lintas route. Angka Edge diukur pada localhost dan dapat bervariasi menurut cache dan pemuatan route. [Laporan Edge](END_TO_END_TEST_REPORT.md).
