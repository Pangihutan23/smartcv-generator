# Regresi dan performa Prompt 18

Audit 2 Desember 2026 memakai konfigurasi SmartCV lokal, fixture sintetis dan transaksi rollback. Ruff memeriksa kode API, migrasi, tes, ML dan skrip. Frontend memakai script aktual `lint`, `typecheck`, `test` dan `build`. Edge memakai Playwright Python dan build produksi.

| Suite | Lulus | Gagal | Dilewati |
|---|---:|---:|---:|
| Backend | 180 | 0 | 0 |
| ML | 30 | 0 | 0 |
| Frontend Vitest | 26 | 0 | 0 |
| Browser Edge | 7 | 0 | 0 |
| Aksesibilitas, bagian dari Edge | 3 | 0 | 0 |
| Keamanan, pengulangan subset backend | 21 | 0 | 0 |
| End-to-end, sama dengan Edge | 7 | 0 | 0 |

Backend dan ML bertambah dari 196 ke 210 hasil lulus. Ruff, `pip check`, ESLint, TypeScript, dan build Next.js lulus. Satu percobaan Vitest paralel dengan build melampaui timeout 5 detik pada enam tes. Pengulangan terpisah memakai `--maxWorkers=1` lulus 26/26 dengan timeout yang sama. Suite ML sendiri harus dijalankan dari root proyek agar namespace `apps` dapat diimpor. Script Node `test:e2e` memiliki konfigurasi tanpa spec di `tests/e2e`; hasil browser berasal dari suite Python yang berisi workflow aktual.

## Pengukuran dibanding Prompt 17

| Operasi | Prompt 17 | Prompt 18 |
|---|---:|---:|
| Matching CV tunggal, median | 75,07 ms | 105,12 ms |
| Perbandingan dua CV, median | 95,43 ms | 94,94 ms |
| Pemuatan model hybrid dingin | 12.986,11 ms | 12.129,16 ms |
| PDF, rentang 10 sampel | 0,965–4,190 dtk | 0,642–3,636 dtk |
| PDF, rerata | 1,86 dtk | 1,46 dtk |
| DOMContentLoaded dashboard | Median 85 ms dari 4 navigasi | 165 ms pada navigasi build final |
| JavaScript terenkode untuk navigasi dashboard | 261.727 B | 280.083 B pada navigasi build final |
| Working set Next.js | 75.280.384 B pada startup | 82.059.264 B setelah readiness final |
| Working set worker FastAPI | — | 62.627.840 B saat idle setelah readiness |
| Gemini, median total dengan langkah lokal | Lihat artefak historis | 2,082 dtk (21 skenario) |
| Bundle JavaScript statis | 1.159.250 B, 25 file | 1.159.590 B, 25 file |
| Bundle CSS statis | 73.731 B, 6 file | 74.178 B, 6 file |
| Build Next.js | — | 8,47 dtk dengan cache |

Pengukuran pencocokan tunggal pada sampel ini lebih lambat 30,05 ms. Hasil perbandingan dua CV berada dekat baseline. Pengukuran dingin berlangsung terpisah dari inferensi yang sudah memuat model. Perbedaan cache, proses lokal, variasi scheduler, tahap pengambilan working set dan ukuran sampel membatasi kesimpulan performa. [Performa Prompt 17](BACKEND_PERFORMANCE_AUDIT.md) · [Frontend Prompt 17](FRONTEND_FINAL_AUDIT.md) · [Gemini](GEMINI_FINAL_VERIFICATION.md)

Pada pengulangan build sesaat sebelum final, satu navigasi Edge menghasilkan 92 ms dan 297.697 B. Working set Next.js saat itu 86.917.120 B setelah tes browser. Sampel navigasi tunggal sensitif terhadap respons cache dan fase pemuatan.

Pengukuran TestClient memakai lima permintaan per operasi. SQL mencatat waktu cursor, sehingga waktu SQL mencakup semua query dari satu permintaan. P95 nearest-rank untuk lima input sama dengan maksimum.

| Operasi | Median API ms | P95 API ms | Rerata SQL ms | Jumlah cursor |
|---|---:|---:|---:|---:|
| Login | 106,82 | 129,32 | 2,37 | 5 |
| Buat entri Repository | 18,37 | 28,25 | 4,54 | 6 |
| Baca entri Repository | 16,21 | 17,93 | 2,55 | 5 |
| Edit entri Repository | 20,80 | 27,55 | 4,88 | 8 |
| Hapus entri fixture | 16,90 | 21,02 | 3,24 | 6 |
| Buat CV | 17,69 | 19,31 | 3,00 | 5 |
| Edit CV | 18,79 | 20,44 | 3,50 | 6 |
| Preview CV | 22,12 | 27,93 | 4,46 | 7 |
| Parse PDF | 1.070,38 | 1.468,93 | 1,87 | 3 |
| Matching CV tunggal | 105,12 | 208,94 | 5,24 | 6 |
| Perbandingan dua CV | 94,94 | 110,53 | 4,39 | 8 |

Semua 55 permintaan benchmark dan 15 tes file verifikasi lulus. Matriks PDF mencakup 10 hasil render, dengan median 1,379 detik dan P95 3,636 detik.
