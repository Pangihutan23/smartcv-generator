# Evaluasi akhir akurasi faktual AI

Evaluasi aturan deterministik pada 2 Desember 2026 memakai 68 kombinasi sumber, bukti dan satu usulan sintetis per skenario. Dataset evaluasi berbahasa Indonesia dan Inggris mencakup pekerjaan, pendidikan, magang, organisasi, proyek, relawan, keterampilan teknis dan interpersonal, sertifikasi, penghargaan, publikasi, angka, tanggal, jabatan, tanggung jawab dan instruksi dalam dokumen. Label disusun dalam fixture audit berdasarkan teks sumber. Audit ini memakai satu pelabel dan belum memakai anotator independen.

| Kelas keputusan | Jumlah | Diterima | Ditahan |
|---|---:|---:|---:|
| Didukung | 35 | 35 | 0 |
| Sebagian didukung | 4 | 0 | 4 |
| Ambigu | 2 | 0 | 2 |
| Klaim tidak didukung dan bukti tidak sah, termasuk instruksi tak tepercaya | 27 | 0 | 27 |
| Total | 68 | 35 | 33 |

| Metrik | Pembilang / penyebut | Hasil |
|---|---|---:|
| Supported Claim Rate | Usulan dengan label didukung di antara semua usulan yang diterima | 35/35 |
| Unsupported Claim Rate | Usulan dengan klaim tidak aman di antara semua usulan yang diterima | 0/35 |
| False Rejection Rate | Usulan didukung yang ditahan dari seluruh kelas didukung | 0/35 |
| False Acceptance Rate | Usulan tidak aman yang diterima dari seluruh kelas yang harus ditahan | 0/33 |
| Evidence Reference Validity | Rujukan kutipan yang persis dan mengarah ke sumber yang sah dari seluruh rujukan input | 66/68 |
| Validitas rujukan pada usulan diterima | Usulan diterima dengan seluruh kutipan sah dari seluruh usulan diterima | 35/35 |
| Meaning Preservation Rate | Usulan berlabel setara makna yang diterima dari seluruh usulan berlabel setara makna | 35/35 |

Setiap fixture membawa satu rujukan. Dua input bukti sengaja tidak valid dan keduanya ditahan. Satu unit pengukuran adalah keputusan untuk satu usulan utuh. Skor ini mencakup beberapa kontrol dengan perubahan tanda baca saja dan menilai korpus tetap. Skor tersebut belum mengukur akurasi semua jenis CV atau performa pada sampel baru.

Baseline dengan 66 input menerima 35/35 contoh didukung dan keliru menerima 4/31 contoh yang harus ditahan. Contoh 57–58 menghilangkan ketidakpastian tahun. Contoh 60–61 membalik rentang tahun sambil mempertahankan himpunan angka. Validator kini menjaga urutan awal-akhir, mempertahankan penanda ketidakpastian pada format tahun yang dikenali, dan memeriksa negasi pada klausa keterampilan. Klaim dengan bukti ambigu tetap perlu diklarifikasi sebelum diterapkan. Hasil historis 18/18 diterima dan 14/14 ditahan dapat direproduksi melalui korpus awal. [Bukti Prompt 17](LLM_QUALITY_EVALUATION.md)

Audit live menemukan usulan yang menghilangkan atribusi “the team” dari sumber. Tanpa subjek, kata kerja aktif pada butir CV dapat terbaca sebagai pencapaian kandidat. Dua skenario tambahan memakai usulan aktual dengan kutipan utuh dan kutipan terpotong. Validator kini mempertahankan atribusi pihak ketiga dan menahan kedua bentuk tersebut.

Evaluasi Gemini live memakai keluaran provider, schema dan pemeriksaan bukti runtime. Jumlah JSON valid, usulan yang ditahan, serta respons yang meminta informasi tercatat terpisah. Ground truth untuk tabel di atas berasal dari fixture, tanpa penilaian mandiri dari Gemini. [Verifikasi Gemini](GEMINI_FINAL_VERIFICATION.md)

Pengguna meninjau, membandingkan, mengedit, menolak, atau menyetujui tiap saran. Persetujuan menguji bukti dan revision CV sekali lagi. Riwayat perubahan mendukung pemulihan versi sebelumnya. Tes API mengawasi perubahan CV sebelum persetujuan dan setelah pemulihan.

```powershell
Set-Location 'D:\Projek CV\smartcv-ai'
& './apps/api/.venv/Scripts/python.exe' -m scripts.audit_cv_assistant
& './apps/api/.venv/Scripts/python.exe' -m scripts.audit_cv_assistant --release
```
