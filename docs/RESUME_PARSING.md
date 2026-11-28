
# Resume Parser SmartCV AI

Buka [Resume Parser](http://localhost:3000/dashboard/ai/resume-parser) setelah menjalankan API dan frontend. Masuk dengan akun aktif, pilih satu PDF atau DOCX, lalu klik **Extract information**. Antarmuka menampilkan tahap aktual dari API melalui NDJSON. File pengguna diproses terpisah dari data riset sintetis.

## Arsitektur

| Bagian | Modul | Tanggung jawab |
| --- | --- | --- |
| Baca dokumen | `apps/ml/resume_parsing/documents.py`, `worker.py` | Pemeriksaan berkas dan ekstraksi struktur di proses Python terpisah dengan batas waktu |
| Deteksi dan ekstraksi | `sections.py`, `entities.py`, `skills.py` | Pengenalan heading Indonesia dan Inggris, kontak, entri per kategori, dan skill |
| Bantuan kontekstual | `llm.py`, `apps/api/app/services/resume_provider.py` | Ekstraksi JSON opsional serta pemeriksaan petikan dan nilai terhadap baris sumber |
| Validasi dan penggabungan | `schemas.py`, `evidence.py`, `parser.py` | Skema Pydantic, validasi posisi, penggabungan duplikat dan penandaan konflik |
| API dan penyimpanan | `app/api/v1/endpoints/resume.py`, `app/services/resume_import.py` | Autentikasi aktif, token persetujuan terikat sesi, impor transaksional melalui repository |
| Workspace | `apps/web/src/app/dashboard/ai/resume-parser/` | Unggah, status proses, review bukti, edit, seleksi dan ringkasan impor |

## Dokumen, entitas, dan skill

- **PDF.** PyMuPDF membaca blok teks berdasarkan perkiraan urutan baca dan mencatat halaman serta kotak koordinat. Buka kunci PDF sebelum mengunggah. Parser meminta salinan yang sudah melalui OCR jika dokumen berupa gambar dan hampir tanpa teks. PDF campuran menampilkan peringatan untuk halaman yang mungkin memerlukan OCR. [Dokumentasi PyMuPDF](https://pymupdf.readthedocs.io/en/latest/page.html)
- **DOCX.** python-docx membaca paragraf, heading, daftar dan sel tabel pada bagian utama menurut urutan dokumen. Referensi seperti `4.r1c2.1` menunjuk pada tabel keempat, baris pertama, sel kedua, paragraf pertama. Tautan HTTP(S) yang terlihat dalam relasi hyperlink dapat muncul sebagai teks sumber. [Dokumentasi python-docx](https://python-docx.readthedocs.io/en/latest/api/document.html)
- **Bukti.** Setiap saran memuat petikan asli, heading, metode, dan offset dalam blok. Backend memeriksa ID blok, halaman atau paragraf, koordinat jika tersedia, dan kecocokan petikan secara persis. Saran dengan bukti invalid dikeluarkan. Nilai yang diusulkan memakai Unicode NFC dan spasi yang dirapikan. Petikan tetap memakai teks sumber. Perbedaan antar-saran dapat ditandai untuk ditinjau.

Heading seperti `Pendidikan`, `Pengalaman Kerja`, `Organisasi`, `Projects`, dan `Certifications` memandu pemetaan. Aturan membagi pengalaman pada batas entri seperti jabatan dan pemberi kerja, serta mengenali penanda proyek di luar heading proyek. Teks yang tidak terklasifikasi ditampilkan di **Other information** dan dapat dipetakan pengguna ke kategori repositori.

Kontak mencakup nama, email, telepon, lokasi berlabel, headline berlabel, dan URL LinkedIn, GitHub, portofolio atau situs. Kontak dan ringkasan dipetakan ke entri khusus dalam bagian **Informasi kontak** atau **Ringkasan CV**. Pendidikan, pekerjaan, magang, organisasi, kepanitiaan, relawan, proyek, sertifikasi, prestasi, kursus, publikasi, bahasa, dan skill memanfaatkan skema repositori. Rentang tahun dan tanggal ambigu tampil dalam format sumber. Gunakan editor jika tanggal lengkap tersedia atau jika tingkat bahasa, kategori skill, atau skala IPK perlu diperjelas.

Kamus berasal dari `datasets/metadata/skill_vocabulary.csv`. Pencocokan memperhatikan batas kata, huruf, spasi, dan simbol seperti `C++`, `C#`, `.NET`, `Node.js`, dan `CI/CD`. Jika CSV tidak tersedia, parser memakai aturan lokal dan memberi peringatan. Skill di luar kamus tampil sebagai skill kontekstual atau belum terpetakan. RapidFuzz hanya menyarankan kemungkinan alias. Kategori parser yang lebih rinci tampil di pratinjau. Impor menggunakan pilihan `technical` atau `soft` dari repositori.

## LLM opsional

Konfigurasi berbagi `.env` proyek. Isi `LLM_PROVIDER`, `LLM_BASE_URL`, dan `LLM_MODEL` untuk penyedia yang mendukung protokol `chat/completions` dengan keluaran JSON. Penyedia eksternal juga memerlukan HTTPS dan `LLM_API_KEY`. URL dasar boleh diakhiri `/chat/completions`.

Mode lokal adalah default. Jika penyedia tersedia, pengguna dapat mengaktifkan bantuan secara eksplisit untuk satu proses. Untuk penyedia eksternal, kontrol menyebut host tujuan dan menjelaskan pengiriman teks. Permintaan memakai bagian teks yang dibatasi. Nilai JSON dan petikan wajib ditemukan pada baris sumber. Jika penyedia gagal atau respons tidak valid, hasil lokal tetap tersedia. Kecocokan petikan belum memastikan ketepatan interpretasi, sehingga pengguna tetap perlu meninjau saran.

## API dan persetujuan

Ketiga rute memerlukan bearer token akun aktif.

| Rute | Masukan | Keluaran |
| --- | --- | --- |
| `GET /api/v1/ai/resume/config` | Sesi aktif | Batas unggahan, batas halaman dan host bantuan jika tersedia |
| `POST /api/v1/ai/resume/parse` | `multipart/form-data`, field `file`, flag opsional `llm_consent` | Pratinjau JSON. `Accept: application/x-ndjson` mengalirkan `stage`, `result`, atau `error`. |
| `POST /api/v1/ai/resume/import` | `items` dengan `id`, `approval_token`, `category`, `values`, `selected: true` dan `review_status: confirmed` | Jumlah tersimpan, kategori yang diperbarui, dan ID yang dilewati karena duplikat |

Token berlaku satu jam dan mengikat ID saran, pengguna, sesi, dan kategori awal. Saran yang belum terklasifikasi bisa dipetakan ulang. Payload edit diperiksa kembali terhadap skema dan kepemilikan referensi repositori. `section_name` dapat memilih atau membuat bagian entri khusus yang disetujui. Seluruh impor di-rollback jika salah satu entri gagal. Impor ulang dengan nilai sama melewati duplikat. Identitas skill dan bahasa mengikuti normalisasi nama dalam katalog pengguna.

Lihat petikan di setiap tab, gunakan **Edit** atau **Reject**, lalu centang entri yang ingin disimpan. **Review import** merangkum pilihan pengguna. Data tersimpan setelah **Confirm import** dan konfirmasi transaksi dari server. Tombol **Open My Repository** membuka hasil. Untuk memakai entri dalam CV, pilih sendiri dari editor yang sudah ada. Impor memakai skema PostgreSQL `0004_cv_builder` dan menulis melalui repositori. Profil akun dan snapshot CV berada di luar operasi impor.

## Privasi dan batas sumber daya

Default unggahan 10 MiB, maksimal 20 halaman PDF, maksimal 400 entri dan 32 MiB ukuran DOCX saat diurai. Pengaturan tersedia melalui `RESUME_UPLOAD_MB`, `RESUME_PDF_PAGES`, `RESUME_ARCHIVE_MB`, `RESUME_ARCHIVE_ENTRIES`, dan `RESUME_TIMEOUT_SECONDS`. Ekstraksi memakai tenggat default 15 detik dan dua slot per proses API. Validasi memeriksa ekstensi, MIME, signature, struktur arsip, XML, dan kompleksitas teks. Unggahan multipart dapat memakai spool sementara sistem yang ditutup setelah dibaca. Dokumen dan pratinjau tidak disimpan sebagai riwayat server. Log tidak memuat isi dokumen. Penyedia eksternal hanya menerima teks ketika pengguna menyetujuinya untuk proses itu.

## Evaluasi dan pengujian

```powershell
# Dari root proyek
.\apps\api\.venv\Scripts\python.exe scripts/evaluate_resume_skills.py
# Dari apps/api
.\.venv\Scripts\python.exe -m pytest -q
```

Evaluasi memakai ringkasan dan bullet pengalaman dari 10.000 CV sintetis. Terdapat 30.000 prediksi kanonis dengan 30.000 petikan yang lolos validasi posisi. Sebanyak 3.172 prediksi cocok dengan 64.888 referensi skill terstruktur pada CV yang sama. Estimasi mikro terhadap referensi lemah adalah **10,57% presisi** dan **4,89% recall**. Daftar terstruktur tidak menganotasi posisi skill dalam teks dan dapat memuat skill yang tidak muncul di kolom evaluasi.

Uji terkontrol membuat PDF atau DOCX sintetis dalam memori. Uji integrasi memakai koneksi database SmartCV AI dengan rollback. Untuk uji browser, jalankan frontend, isi `SMARTCV_RESUME_BROWSER_URL` dengan URL frontend tersebut, lalu gunakan `pytest tests/integration/test_resume_browser.py`. Uji memakai Edge headless dan instans API sementara.

## Keterbatasan

PDF multikolom dapat memiliki urutan baca yang keliru. DOCX dibaca dari bagian utama sehingga header/footer, komentar dan kotak teks khusus mungkin terlewat. Pemisahan entri heuristik bergantung pada heading dan pemisah yang konsisten. Tanggal parsial tetap perlu ditinjau. Gambar tidak dapat dibaca sebagai teks tanpa OCR. Batas file, halaman, teks, dan waktu membatasi kerja parser, sementara proses anak berbagi memori dengan sistem.
