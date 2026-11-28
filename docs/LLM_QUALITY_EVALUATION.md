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
