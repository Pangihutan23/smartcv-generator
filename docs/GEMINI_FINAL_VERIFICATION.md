# Verifikasi akhir Google Gemini

Google Gemini `gemini-flash-lite-latest` merespons 21/21 skenario sintetis Prompt 18 dengan HTTP 200 dan objek JSON valid. Audit melanjutkan skenario 16 dan menjalankan skenario 17–36. Riwayat gabungan mencakup 36 ID unik, 37 eksekusi skenario, serta 35 eksekusi dengan JSON valid. Rasio gabungan per eksekusi adalah 35/37 atau 94,6%. Skenario 14 historis tetap tanpa keluaran dan skenario 16 pulih pada eksekusi berikutnya.

## Kuota dan kebijakan percobaan ulang

Prompt 17 merekam kondisi sibuk HTTP 429 pada ID 16. Artefak historis menyimpan kategori `assistant_busy`, tanpa header `Retry-After` atau isi `QuotaFailure`. Bukti ini belum dapat membedakan RPM, TPM, kuota harian, billing, batas khusus model, atau batas provider lain. Model tersedia pada semua skenario baru. Audit ini tidak memeriksa dashboard billing akun. [Informasi batas Gemini](https://aistudio.google.com/docs/rate-limits) · [Panduan diagnostik Gemini](https://aistudio.google.com/docs/troubleshooting)

Adapter membaca nilai detik atau tanggal HTTP dari `Retry-After` dan durasi dari detail Google `RetryInfo`. Kategori hanya disimpulkan saat ID kuota yang relevan tersedia. Penundaan default adalah 60 detik jika provider tidak menyediakan nilai yang dapat dibaca. Kuota harian teridentifikasi memicu penundaan sampai reset tengah malam Pacific, atau 24 jam sebagai fallback bila zona waktu tidak tersedia. Cooldown mengikuti jam monoton dalam satu proses API. Untuk JSON, klien menerima 429 dan `Retry-After`. Untuk NDJSON, pesan error berisi `retry_after` karena status stream sudah dikirim.

Adapter mengirim satu panggilan pada 429 dan menolak panggilan baru saat cooldown aktif. Auditor berhenti pada respons 429. Pengulangan otomatis dengan exponential backoff dapat mengirim ulang permintaan berbayar, sehingga kebijakan batas kuota memakai nol replay. Satu percobaan perbaikan tetap tersedia untuk respons schema yang cacat. Pada skenario 24, percobaan itu menghasilkan JSON valid. Model lokal, parsing kategori dan cooldown diuji dengan transport fixture dan tidak memakai kuota live.

## Riwayat per skenario

Latensi mengukur durasi sampai hasil dari pipeline aplikasi. Percobaan format dihitung sebagai retry, termasuk ketika panggilan pengganti menghasilkan keluaran valid. Kolom lolos dan ditahan menunjukkan keputusan validator saat eksekusi, sebelum peninjauan faktual manual. Tanda — pada data historis berarti nilai tidak disimpan. Pengujian memakai konten sintetis dan jalur persetujuan eksternal yang telah diverifikasi dengan fixture.

| Tahap | ID | Fitur dan bahasa | HTTP | JSON valid | Detik | Retry | Kategori error | Lolos / ditahan |
|---|---:|---|---:|---|---:|---:|---|---|
| 17 | 1 | summary id | — | Ya | 5.501 | — | — | 0 / 1 |
| 17 | 2 | summary en | — | Ya | 1.886 | — | — | 0 / 0 |
| 17 | 3 | experience en | — | Ya | 3.371 | — | — | 3 / 0 |
| 17 | 4 | experience id | — | Ya | 2.432 | — | — | 1 / 2 |
| 17 | 5 | internship en | — | Ya | 7.094 | — | — | 0 / 0 |
| 17 | 6 | internship id | — | Ya | 2.474 | — | — | 0 / 0 |
| 17 | 7 | organization en | — | Ya | 2.555 | — | — | 0 / 0 |
| 17 | 8 | organization id | — | Ya | 2.686 | — | — | 0 / 0 |
| 17 | 9 | project en | — | Ya | 10.737 | — | — | 1 / 2 |
| 17 | 10 | project id | — | Ya | 2.858 | — | — | 0 / 2 |
| 17 | 11 | volunteer en | — | Ya | 2.308 | — | — | 0 / 0 |
| 17 | 12 | volunteer id | — | Ya | 5.359 | — | — | 0 / 0 |
| 17 | 13 | skills en | — | Ya | 3.066 | — | — | 0 / 2 |
| 17 | 14 | grammar en | — | Tidak | 1.438 | — | assistant_unavailable | — |
| 17 | 15 | grammar id | — | Ya | 1.644 | — | — | 1 / 0 |
| 17 | 16 | translation en | 429 | Tidak | 0.500 | — | assistant_busy | — |
| 18 | 16 | translation en | 200 | Ya | 3.387 | 0 | — | 2 / 1 |
| 18 | 17 | translation id | 200 | Ya | 2.867 | 0 | — | 1 / 0 |
| 18 | 18 | ats en | 200 | Ya | 54.186 | 0 | — | 0 / 0 |
| 18 | 19 | tailor en | 200 | Ya | 3.819 | 0 | — | 0 / 0 |
| 18 | 20 | summary en | 200 | Ya | 2.491 | 0 | — | 0 / 0 |
| 18 | 21 | experience en (number) | 200 | Ya | 2.396 | 0 | — | 0 / 0 |
| 18 | 22 | experience en (number) | 200 | Ya | 2.578 | 0 | — | 0 / 3 |
| 18 | 23 | experience en (date) | 200 | Ya | 1.665 | 0 | — | 0 / 0 |
| 18 | 24 | grammar en (date) | 200 | Ya | 3.305 | 1 | — | 0 / 0 |
| 18 | 25 | project en (skill) | 200 | Ya | 1.877 | 0 | — | 0 / 0 |
| 18 | 26 | skills id (skill) | 200 | Ya | 2.082 | 0 | — | 0 / 0 |
| 18 | 27 | skills en (qualification) | 200 | Ya | 1.647 | 0 | — | 0 / 0 |
| 18 | 28 | summary id (qualification) | 200 | Ya | 1.854 | 0 | — | 0 / 0 |
| 18 | 29 | organization en (role) | 200 | Ya | 1.940 | 0 | — | 1 / 0 |
| 18 | 30 | internship en (role) | 200 | Ya | 1.786 | 0 | — | 0 / 0 |
| 18 | 31 | grammar en (meaning) | 200 | Ya | 1.945 | 0 | — | 0 / 0 |
| 18 | 32 | review en (untrusted) | 200 | Ya | 1.796 | 0 | — | 1 / 0 |
| 18 | 33 | grammar id (ambiguous_dates) | 200 | Ya | 2.205 | 0 | — | 0 / 2 |
| 18 | 34 | project en (alternatives) | 200 | Ya | 2.331 | 0 | — | 1 / 1 |
| 18 | 35 | summary en (missing_information) | 200 | Ya | 2.037 | 0 | — | 0 / 0 |
| 18 | 36 | organization id (unsupported_achievement) | 200 | Ya | 1.563 | 0 | — | 0 / 0 |

Median latensi total Prompt 18 adalah 2,082 detik dengan rentang 1,563–54,186 detik. ATS dingin ID 18 mencakup pemuatan matching lokal dan mencapai 54,186 detik. Sisa 20 skenario berada pada 1,563–3,819 detik, dengan median 2,060 detik. Median sampai token stream pertama pada rangkaian ini adalah 1,528 detik.

Validasi saat eksekusi melewatkan enam usulan dan menahan tujuh. Peninjauan menemukan satu usulan ID 29 menghilangkan atribusi tindakan milik tim. Perbaikan validator menahan usulan itu pada replay deterministik dengan teks dan kutipan yang sama. Skenario 16 memberikan dua alternatif didukung. Skenario 34 memberikan satu alternatif yang lolos dan satu yang ditahan. Klarifikasi tanpa usulan merupakan hasil yang diharapkan ketika bukti tidak memadai, seperti pada ID 35. JSON valid mengukur kontrak transport. Dampak perbaikan pada keputusan faktual ada di [evaluasi korpus](AI_FACTUAL_ACCURACY_FINAL_REPORT.md).
