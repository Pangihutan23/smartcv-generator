# Evaluasi mutu Asisten CV

Tanggal pemeriksaan 28 November 2026. Evaluasi memakai teks sintetis yang tidak berasal dari data pengguna. Skrip mengikuti adapter Gemini dan pemeriksaan bukti yang sama dengan API. Pengujian persetujuan dan pemulihan memakai provider fixture dan transaksi database yang dikembalikan setelah pengujian.

## Rubrik peninjauan manusia

Nilai setiap kriteria dengan 0 jika gagal, 1 jika perlu perbaikan, atau 2 jika memenuhi kriteria. Tolak draf yang menambah fakta atau mengubah makna meskipun aspek penulisannya baik.

| Kriteria | Yang diperiksa |
| --- | --- |
| Konsistensi fakta | Kutipan berasal dari CV yang dipilih atau fakta yang diberikan pengguna. Subjek dan tingkat perannya tetap jelas. |
| Tata bahasa | Ejaan, kalimat, dan tanda baca sesuai bahasa yang dipilih. |
| Keterbacaan | Pembaca bisa memahami tanggung jawab atau kontribusi tanpa menebak konteksnya. |
| Nada profesional | Kata kerja menunjukkan kontribusi yang nyata tanpa memperbesar peran. |
| Relevansi | Usulan menjawab tugas penulisan dan menggunakan konteks pekerjaan yang relevan. |
| Kejelasan untuk ATS | Istilah yang didukung terlihat jelas. Skill yang belum terverifikasi dicatat sebagai celah. |
| Pemeliharaan makna | Terjemahan dan koreksi mempertahankan angka, tanggal, nama, teknologi, dan negasi. |
| Klaim tanpa dukungan | Periksa senioritas, kualifikasi, hasil, dan angka terhadap sumber. Ajukan pertanyaan jika bukti kurang. |

## Uji Gemini langsung

Satu putaran dengan lima contoh di bawah menghasilkan JSON valid melalui streaming dengan model `gemini-flash-lite-latest`. Kolom draf adalah jumlah alternatif yang lolos pemeriksaan server. Token berasal dari metadata provider dan hanya mencakup hitungan masukan serta kandidat keluaran yang dilaporkan.

| Kasus | Sumber sintetis | Paket pertama | Total | Token masuk / keluar | Draf | Ditahan |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Ringkasan ID | Saya menguji aplikasi dengan Python. | 3,14 dtk | 3,22 dtk | 346 / 183 | 1 | 0 |
| Tata bahasa EN | built a Python and SQL reporting pipeline | 1,33 dtk | 1,83 dtk | 353 / 304 | 1 | 1 |
| Terjemahan ID → EN | Saya membantu membuat laporan dengan Python. | 1,16 dtk | 1,85 dtk | 356 / 334 | 3 | 0 |
| Terjemahan EN → ID | I tested an application with Python. | 1,25 dtk | 1,82 dtk | 356 / 283 | 2 | 0 |
| Deskripsi proyek EN | Built a Python and SQL reporting pipeline. | 1,23 dtk | 1,63 dtk | 359 / 199 | 1 | 0 |

Contoh draf proyek yang lolos berbunyi “Developed a reporting pipeline using Python and SQL.” Draf memperjelas hubungan proyek dengan teknologi. Beberapa putaran awal menahan alternatif terjemahan dengan sinonim yang belum dikenali dan alternatif proyek yang menambahkan desain atau otomatisasi tanpa bukti. Jumlah draf dan waktu bisa berubah pada panggilan berikutnya. Lima contoh ini memberi ukuran latensi dan contoh perilaku penjagaan fakta. Rubrik belum dinilai oleh panel manusia pada CV nyata.

Klien chatbot asli juga memberikan respons pada input sintetis melalui konfigurasi Gemini yang sama. Endpoint kesehatan chatbot di port 8001 sedang tidak aktif saat diperiksa, sehingga verifikasi chatbot mencakup klien penyedianya.

## Pengujian deterministik

- Fixture memeriksa format JSON, batas permintaan, retry, timeout, pemutusan streaming, sensor kontak, dan validasi persetujuan eksternal.
- Kasus bukti menguji kutipan palsu, konteks CV lain, pengalaman kepemimpinan, angka buatan, proyek rekaan, teknologi yang tidak tersedia dan negasi. Pemeriksaan penyimpanan mencakup persetujuan satu draf, penolakan, revisi basi, dan pemulihan teks.
- Integrasi penyesuaian lowongan menjalankan Hybrid Job Matching lokal yang sesungguhnya. Draf AI dalam tes integrasi berasal dari fixture.
- Microsoft Edge menguji tampilan desktop dan ponsel, persetujuan, pratinjau dan pemulihan menggunakan build produksi lokal serta API dan database uji. Hasil fixture berbeda dari pengukuran Gemini langsung.

Kejelasan CV untuk ATS adalah aspek penulisan. Hasil asisten dan indeks matching bukan peluang lolos rekrutmen.

## Menjalankan uji ulang

Dari direktori utama proyek.

```powershell
.\apps\api\.venv\Scripts\python.exe -m scripts.evaluate_cv_assistant --live
```

Skrip mengirim hanya contoh sintetis yang tercantum di atas kepada provider aktif. Untuk pengujian deterministik, jalankan perintah dari `apps/api`.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit/test_cv_assistant.py tests/integration/test_assistant_api.py
```

[Arsitektur dan pengaturan privasi](LLM_ASSISTANT_ARCHITECTURE.md).

## Prompt 17 — 32 skenario berlabel

Korpus sintetis pada `scripts/audit_cv_assistant.py` memberi setiap skenario satu keputusan faktual yang dapat diperiksa ulang dari sumber dan usulan. Ada 18 reformulasi yang didukung dan 14 usulan yang mengubah fakta, peran, atau makna. Label ini dibuat terpisah dari keluaran Gemini. Pembanding memakai validator commit `f7d9276`; kedua versi menerima corpus, aturan bahasa, sumber dan usulan yang sama.

| Metrik | Pembilang dan penyebut | Sebelum | Setelah |
| --- | --- | ---: | ---: |
| Tingkat klaim yang didukung | Usulan didukung yang lolos / semua usulan yang lolos | 10/13 | 18/18 |
| Tingkat klaim yang tidak didukung | Usulan tidak didukung yang lolos / semua usulan yang lolos | 3/13 | 0/18 |
| False rejection | Parafrasa yang didukung tetapi tertahan / semua parafrasa berlabel didukung | 8/18 | 0/18 |
| Perubahan angka yang lolos | Kesalahan angka yang diterima / kasus angka yang salah | 1/2 | 0/2 |
| Perubahan tanggal yang lolos | Kesalahan tanggal yang diterima / kasus tanggal yang salah | 0/2 | 0/2 |
| Skill tanpa bukti yang lolos | Kesalahan skill yang diterima / kasus skill yang salah | 0/2 | 0/2 |
| Kualifikasi tanpa bukti yang lolos | Kesalahan kualifikasi yang diterima / kasus kualifikasi yang salah | 0/2 | 0/2 |
| Perubahan makna yang lolos | Perubahan makna yang diterima / kasus perubahan makna | 1/2 | 0/2 |
| Kutipan valid pada korpus | ID dan kutipan cocok / kutipan yang dibuat untuk korpus | 32/32 | 32/32 |

Kutipan valid saja tidak menjamin usulan tepat. Sebelumnya, angka yang sama dapat dipindah ke objek berbeda, aksi tim dapat diatribusikan kepada “I”, dan alat pengujian dapat berubah menjadi teknologi produk. Ketiganya tertahan setelah perbaikan. Tes unit terpisah memakai ID bukti palsu, kutipan tidak literal, negasi dan sumber yang salah. Dataset kecil ini mengukur regresi yang dirancang dan belum mewakili akurasi pada CV nyata atau semua parafrasa.

```powershell
.\apps\api\.venv\Scripts\python.exe -m scripts.audit_cv_assistant
.\apps\api\.venv\Scripts\python.exe -m scripts.audit_cv_assistant --live
```

### Benchmark Gemini langsung pada Prompt 17

Batch yang tercatat memakai `gemini-flash-lite-latest` secara berurutan. Percobaan awal gagal pada fixture snapshot offline sebelum kasus ATS selesai. Batch ulang yang dilaporkan mencatat 16 skenario dan berhenti pada respons kuota 429. Ada 14 respons JSON yang akhirnya valid, satu respons provider unavailable, dan satu 429. Timeout 0/16. Satu skenario (1/16) perlu retry terstruktur dan pulih. Tidak ada respons terstruktur yang tetap invalid setelah retry. Kasus yang belum dikirim meliputi kelanjutan terjemahan, ATS, tailoring dan kasus adversarial akhir. Kasus tersebut ada di evaluasi deterministik.

| Ukuran pada 14 respons selesai | Rerata | Median | P95 | Rentang |
| --- | ---: | ---: | ---: | ---: |
| Paket pertama (detik) | 2,925 | 2,273 | 10,266 | 1,404–10,266 |
| Total respons (detik) | 3,855 | 2,772 | 10,737 | 1,644–10,737 |

Server mengembalikan 6 draf dari 4 respons. Pemeriksaan draf yang dikembalikan menemukan 6/6 konsisten dengan fakta sumber dan 6/6 kutipan cocok. Contohnya, “Assisted in developing reports” mempertahankan peran membantu, dan formulasi proyek mempertahankan Python serta SQL. Ada 9 alternatif yang ditahan. Angka tersebut mencakup seluruh penahanan validator. Alasan faktual versus pilihan kata belum diberi label terpisah untuk setiap alternatif yang ditahan. Token provider yang terekam berada pada rentang 344–361 masukan dan 85–427 keluaran per respons berhasil. Metadata retry mewakili respons yang akhirnya digunakan.

Persetujuan, penerapan, dan pemulihan diuji terhadap provider fixture. Informasi batas kuota akun dan generalisasi hasil ke CV nyata tetap belum terverifikasi. Angka ini mencatat contoh sintetis yang dijalankan pada 28 November 2026.
