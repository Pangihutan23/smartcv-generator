# Audit performa backend

Pengukuran 28 November 2026 menggunakan FastAPI TestClient, PostgreSQL lokal, akun dan CV sintetis, dengan satu permintaan aktif per saat. Tiap endpoint di tabel menerima lima permintaan. Durasi SQL adalah jumlah waktu cursor yang tercatat per permintaan. Median dan P95 memakai nearest-rank. Dengan lima sampel, P95 adalah maksimum sampel. Nilai ini menggambarkan mesin pengembangan.

| Operasi | n | Rerata ms | Median ms | P95 ms | SQL rerata ms | Cursor per panggilan | Gagal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| login | 5 | 110,10 | 109,79 | 112,48 | 2,84 | 5 | 0 |
| repository_create | 5 | 20,88 | 19,50 | 27,63 | 5,30 | 6 | 0 |
| repository_read | 5 | 17,44 | 17,28 | 18,42 | 3,14 | 5 | 0 |
| repository_update | 5 | 22,70 | 22,97 | 25,82 | 4,84 | 8 | 0 |
| repository_delete | 5 | 17,87 | 18,88 | 19,96 | 3,36 | 6 | 0 |
| cv_create | 5 | 16,29 | 14,63 | 22,02 | 2,63 | 5 | 0 |
| cv_update | 5 | 18,26 | 19,02 | 23,19 | 3,74 | 6 | 0 |
| cv_preview | 5 | 22,35 | 20,19 | 28,47 | 4,63 | 7 | 0 |
| resume_parse_pdf | 5 | 950,97 | 967,88 | 1036,25 | 1,62 | 3 | 0 |
| matching | 5 | 109,94 | 75,07 | 203,24 | 3,60 | 6 | 0 |
| compare | 5 | 94,49 | 95,43 | 105,18 | 4,91 | 8 | 0 |

Satu pemuatan dingin engine hybrid dalam proses uji memakan 12.986,11 ms. Tabel mencatat matching setelah preload. Batas konkurensi satu inference membantu menghindari tekanan CPU pada mesin lokal. Perbaikan final memastikan generator melepas slot segera setelah menghasilkan respons. Belum ada klaim peningkatan throughput dari perbaikan itu.

Matriks PDF menjalankan 10 render. Rerata 1,86 detik dan P95 4,19 detik dengan 0,97–4,19 detik sebagai rentang sampel. Biaya browser baru dan subprocess parser lebih besar dibanding SQL pada fixture ini.

CV membaca section dan item dalam kueri terpisah yang dikelompokkan. Repo menyertakan pembacaan dan sync relasi skill pada operasi yang relevan. Pemrosesan matching dan Gemini melepaskan transaksi snapshot sebelum inference dan menggunakan antrean/timeout yang sudah ada. PDF memakai renderer dengan slot dan cleanup browser. Autentikasi mencakup biaya hash Argon2id yang dipertahankan.

Latensi asli ringkasan, pengalaman, proyek, terjemahan dan ATS tercatat pada [evaluasi Gemini](LLM_QUALITY_EVALUATION.md). Endpoint chat tetap diuji dengan fixture, tanpa pengukuran live chat terpisah. Breakdown CPU per tahap dan benchmark beban jangka panjang tidak diukur pada putaran ini.
