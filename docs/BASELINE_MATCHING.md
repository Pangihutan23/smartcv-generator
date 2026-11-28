
# Baseline Resume–Job Matching SmartCV AI

Baseline ini mengurutkan CV berdasarkan kecocokan tekstual dan cakupan skill terhadap satu lowongan. Eksperimen berjalan di CPU dengan PyArrow, SciPy, scikit-learn, NumPy, dan Matplotlib di `apps/api/.venv`. Hasil dipakai sebagai pembanding untuk pengembangan matching berikutnya.

## Input terverifikasi

| Artefak | Baris × kolom | Isi dan tipe |
| --- | ---: | --- |
| `datasets/processed/resumes.parquet` | 10.000 × 18 | `resume_id`, `role`, `seniority`, `industry`, `education`, `summary` bertipe string. `years_experience` bertipe int64. `skills` dan `experience_bullets` bertipe list string. Lima field teks dan dua field list memiliki versi `_normalized`. `skill_ids` bertipe list string. |
| `datasets/processed/jobs.parquet` | 2.500 × 20 | `job_id`, `job_title`, `seniority`, `industry`, `description` bertipe string. `must_have_skills`, `nice_to_have_skills`, `responsibilities`, `requirements` bertipe list string. Delapan field konten memiliki versi `_normalized`. `must_have_skill_ids` dan `nice_to_have_skill_ids` bertipe list string. `job_content_group` bertipe string. |
| `datasets/processed/positive_pairs.parquet` | 75.000 × 6 | `job_id`, `resume_id`, `source`, `judgment_status`, dan `split` bertipe string. `relevance_label` bertipe int8 dan selalu `1`. |
| `datasets/splits/{train,validation,test}.parquet` | 60.450 / 7.470 / 7.080 × 6 | Skema pasangan positif yang sama. Setiap row memiliki nama partisi yang sesuai. |
| `datasets/splits/job_assignments.parquet` | 2.500 × 3 | `job_id`, `job_content_group`, `split` bertipe string. |
| `datasets/metadata/skill_vocabulary.csv` | 73 × 9 | ID dan label skill kanonis, varian asli dalam array JSON, frekuensi keseluruhan serta per sumber, dan status pemetaan. |

Input berasal dari snapshot sintetis berbahasa Inggris `BrainResearchGroup/candidate-matching-synthetic` dengan lisensi MIT. Loader mencocokkan hash dan skema, menghitung ulang hash deskripsi, memeriksa ID kanonis, relasi, duplikat, serta gabungan partisi. Nama anak list Arrow dapat tampil sebagai `item` saat ditulis dan `element` saat Parquet dibaca. Pemeriksaan tetap mempertahankan tipe dan nullability. [Kartu dataset](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic)

## Representasi dan algoritme

- **Representasi terstruktur.** Nilai asli dipertahankan untuk inspeksi dan label skill. Teks memakai field `_normalized` dari pipeline bila tersedia. Urutan field dan batas antarbagian dipertahankan, termasuk setiap item heading naratif dan list. Tahun pengalaman yang tersedia direpresentasikan sebagai angka dan kata `years`. Field kosong menghasilkan vektor nol.
- **Skill.** Nama dan varian dalam CSV dipetakan dengan NFC, casefold, dan penyeragaman spasi ke ID kanonis. Pencocokan dilakukan pada himpunan ID unik. Skor memakai 0,80 untuk cakupan wajib dan 0,20 untuk opsional, lalu menormalkan bobot bagian yang tersedia. Cakupan bagian kosong dilaporkan sebagai tidak tersedia. Nama lowongan di luar kosakata tetap terlihat sebagai kebutuhan yang belum cocok dan ikut penyebut. Penjelasan menunjukkan skill cocok, skill wajib atau opsional yang kurang, total overlap dan Jaccard.
- **TF-IDF berbobot field.** Vectorizer word 1–2 gram ber-IDF terlatih sekali, memakai lowercase, frekuensi sublinear, dan `min_df`/`max_df` dari YAML. Setiap field ditransformasi dan dinormalisasi L2 sendiri. Vektor CV atau lowongan adalah jumlah berbobot vektor field yang kemudian dinormalisasi L2. Bobot tahun pengalaman 0,03 ikut kelompok 0,10 konteks CV bersama seniority dan industry yang masing-masing berbobot 0,035. Dot product pada baris L2 menghasilkan cosine. Skor tampilan dibatasi pada 0–1 dan nilai mentah tersedia. [Dokumentasi TfidfVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- **Word dan character n-gram.** Word memakai satu vektor dari semua segmen, tanpa bigram yang menyeberangi batas field, dengan tokenizer yang mempertahankan `C++`, `C#`, `.NET`, `Node.js`, `CI/CD`, dan `SQL`. Validasi membandingkan unigram, unigram+bigram, dan bigram saja. Character memakai `char_wb` dan membandingkan 3–5 dengan 2–4 gram. Uji terkontrol memeriksa singkatan, simbol, dan variasi ejaan. Hasil test mengukur retrieval agregat, dengan pola sintetis repetitif.
- **RRF.** RRF menjumlahkan `1 / (60 + rank)` dari peringkat skill dan TF-IDF berbobot. Komponen yang tidak memiliki peringkat memberi nol. Skor seri diurutkan berdasarkan `resume_id`. Penjelasan menyertakan dua skor dasar dan posisi masing-masing. Skor kemiripan dan skor fusion adalah ukuran retrieval. [Makalah RRF](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf)

### Evaluasi dan batas kebocoran

Fit memakai **2.015 lowongan train dari 192 kelompok** dan **9.918 CV yang muncul dalam relasi train**. Relasi train dipakai untuk menetapkan keanggotaan CV dalam korpus fit. Vectorizer melihat teks dokumen saja. Seluruh **10.000 CV** ditransformasi melalui model terlatih sebagai pool bersama. CSV memasok kamus identitas skill dan tidak memberikan bobot berbasis frekuensi ke skor.

Validasi memakai 249 lowongan dari 24 kelompok dan memilih konfigurasi menurut macro Recall@20, kemudian MRR@20 dan urutan YAML. Test memakai 236 lowongan dari 24 kelompok dengan model dan konfigurasi beku. Irisan job dan kelompok deskripsi antarsplit adalah nol. Irisan CV train–validasi 4.858, train–test 4.575, validasi–test 2.144, dan 2.135 pada ketiganya. Protokol menguji generalisasi ke deskripsi lowongan baru pada pool kandidat bersama. Evaluasi kandidat baru memerlukan split tersendiri.

Recall, Hit Rate, MRR, MAP, dan nDCG dihitung pada K 5, 10, 20, 50, dan 100. Recall memakai jumlah positif tercatat sebagai penyebut, dan pooled recall memakai total pasangan. MAP membagi jumlah presisi pada rank positif dengan min(K, jumlah positif). Binary nDCG memakai gain positif tercatat dan ideal min(K, jumlah positif). Unjudged memiliki gain nol dalam perhitungan itu dan statusnya tetap unjudged. Interval bootstrap 95% mengambil kelompok deskripsi utuh dengan penggantian. Karena hanya 24 kelompok test, interval menggambarkan ketidakpastian dalam snapshot ini. Skor dan variasi kinerja dilaporkan di [hasil eksperimen](BASELINE_EXPERIMENT_RESULTS.md).

### Ringkasan eksperimen

Validasi memilih word unigram dan character 3–5 gram. Pada test, TF-IDF berbobot mencapai Recall@20 0,0254 dan word unigram mencapai MRR@20 0,1380. RRF mencapai Recall@20 0,0249 dan MRR@20 0,1358. Selisih kecil pada snapshot ini perlu dibaca bersama interval bootstrap, skor pada K lain, dan biaya komputasi.

## CLI dan artefak

Jalankan dari root melalui PowerShell.

```powershell
$py = '.\apps\api\.venv\Scripts\python.exe'
& $py scripts/run_matching.py inspect
& $py scripts/run_matching.py evaluate --split validation
& $py scripts/run_matching.py evaluate --split test
& $py scripts/run_matching.py rank --job-id J_000001 --method rrf --top-k 10
& $py scripts/run_matching.py report
# Mengurutkan seluruh rangkaian evaluasi, freeze, test, dan laporan
& $py scripts/run_matching.py compare
```

`rank` menerima `skill`, `tfidf`, `word`, `char`, atau `rrf`, serta top 5, 10, 20, 50, dan 100. `test`, `rank`, dan `report` memeriksa model beku dan hash artefak. Jika input atau konfigurasi berubah, jalankan ulang validasi. `configs/baseline_matching.yaml` menyimpan bobot, ukuran batch, grid, dan seed.

- `models/baseline_matching/baseline.joblib` memuat tiga vectorizer dengan vocabulary dan IDF, kamus skill, dan konfigurasi. Muat artefak joblib dari hasil eksperimen lokal yang tepercaya.
- `frozen_model.json` mencatat timestamp pembuatan, hash manifest dataset, split dan bundel, versi runtime, representasi, serta fingerprint daftar ID korpus train. `validation_results.json` dan `test_results.json` menyimpan metrik, durasi, memori, dan diagnostik. Ranking top-100 pada contoh tetap diverifikasi sebelum dan sesudah reload.
- `visualizations/` memuat tujuh PNG. Pengukuran membedakan waktu pembentukan indeks, waktu skor dan sort, memori CSR, dan RSS proses CPU yang disampel. Durasi dan timestamp dapat berubah antar-run, sementara ranking dan metrik dapat dibandingkan dari masukan yang sama.

## Integrasi dan tahap berikutnya

`apps/ml/matching/service.py` menyediakan `match_resume_to_job`, `rank_resumes_for_job`, dan `explain_match_result`. `apps/ml/matching/skills.py` menyediakan `calculate_skill_coverage`. Pemanggil memasok record dan pool yang sudah diotorisasi. Modul evaluasi hanya memuat dataset riset. Tahap berikutnya bisa membandingkan metode semantik atau hybrid terhadap protokol yang sama, dengan evaluasi tambahan pada teks dan relevansi yang lebih beragam.

Baseline bergantung pada kata dan skill yang terlihat. Teks sintetis berulang, perbedaan bahasa, istilah baru, relevansi parsial, dan banyak skor seri dapat memengaruhi ranking. Untuk penilaian aplikasi, dibutuhkan label relevansi yang lebih lengkap dan hasil kandidat yang ditinjau manusia.
