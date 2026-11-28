# Audit dataset SmartCV AI

**Dataset** Candidate-Job Matching Synthetic Dataset  
**Sumber** Hugging Face, `BrainResearchGroup/candidate-matching-synthetic`, salinan dari repositori Michael Ozon.  
**Lisensi** MIT, sesuai kartu dataset dan metadata Hub.  
**Tanggal pemeriksaan** 22 November 2026 (WIB).  
**Revisi yang diperiksa** `45e73534de4d6e0d86a43855da4404239b4550d0`.  
**Alat** Python 3.12.6 dan PyArrow 23.0.1 yang sudah tersedia.  

[Kartu dataset](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic) · [Pohon repositori](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic/tree/45e73534de4d6e0d86a43855da4404239b4550d0) · [API pohon repositori](https://huggingface.co/api/datasets/BrainResearchGroup/candidate-matching-synthetic/tree/45e73534de4d6e0d86a43855da4404239b4550d0?recursive=true&expand=false) · [API metadata viewer](https://datasets-server.huggingface.co/info?dataset=BrainResearchGroup%2Fcandidate-matching-synthetic)

## Identifikasi dan integritas

Ketiga file dapat ditemukan dan dibaca sampai selesai dengan PyArrow. Nama, tipe, dan jumlah baris selaras dengan kartu dataset. SHA-256 lokal sama dengan OID LFS konten untuk setiap shard repositori, sehingga identifikasi juga terverifikasi byte demi byte. Ukuran MB memakai satuan desimal (1 MB = 1.000.000 byte).

| Dataset | Nama file asli di `D:\Projek CV` | Path repositori | Byte | MB | Baris | Kolom |
|---|---|---|---:|---:|---:|---:|
| resumes | `train-00000-of-00001.parquet` | `resumes/train-00000-of-00001.parquet` | 277.342 | 0,277342 | 10.000 | 9 |
| jobs | `train-00000-of-00001 (1).parquet` | `jobs/train-00000-of-00001.parquet` | 56.026 | 0,056026 | 2.500 | 9 |
| matches | `train-00000-of-00001 (2).parquet` | `matches/train-00000-of-00001.parquet` | 274.261 | 0,274261 | 2.500 | 2 |

| Dataset | SHA-256 sumber dan kedua salinan | Baris per row group |
|---|---|---|
| resumes | `4a25add9c3a620c4c396e867063e390fc8084f9b53ed8135def049303a29d7a4` | 10 × 1.000 |
| jobs | `c13d7c7e0ab510e81117974027de1364f973a27b3cacc8fabfbd8851c352c871` | 1.000, 1.000, 500 |
| matches | `dab24e40948b2da348c6df7072b5b5fe3bb6ef8cab335f88eef5d5667ee79a92` | 1.000, 1.000, 500 |

Ketiga file menggunakan Parquet 2.6, kompresi Snappy, dan dibuat dengan `parquet-cpp-arrow 18.1.0`. Footer menyimpan `ARROW:schema` serta metadata `huggingface` yang mendeklarasikan fitur. Kolom string dan elemen list string memakai tipe fisik Parquet `BYTE_ARRAY`. `years_experience` memakai `INT64`.

Jumlah baris Parquet sesuai dengan hasil baca penuh. Seluruh kolom mengizinkan null menurut skema, dengan **0 nilai null teramati**. Semua kolom list memiliki **0 list kosong** dan **0 elemen null**. Tidak ditemukan duplikasi baris utuh pada ketiga file. Saat `job_id` dikeluarkan dari pembanding, ada satu baris jobs tambahan dengan isi sama dan ID berbeda.

## Skema lokal

### resumes

| Kolom | Tipe Arrow | Null |
|---|---|---:|
| `resume_id` | `string` | 0 |
| `role` | `string` | 0 |
| `seniority` | `string` | 0 |
| `years_experience` | `int64` | 0 |
| `industry` | `string` | 0 |
| `education` | `string` | 0 |
| `skills` | `list<string>` | 0 |
| `summary` | `string` | 0 |
| `experience_bullets` | `list<string>` | 0 |

### jobs

| Kolom | Tipe Arrow | Null |
|---|---|---:|
| `job_id` | `string` | 0 |
| `job_title` | `string` | 0 |
| `seniority` | `string` | 0 |
| `industry` | `string` | 0 |
| `must_have_skills` | `list<string>` | 0 |
| `nice_to_have_skills` | `list<string>` | 0 |
| `description` | `string` | 0 |
| `responsibilities` | `list<string>` | 0 |
| `requirements` | `list<string>` | 0 |

### matches

| Kolom | Tipe Arrow | Null |
|---|---|---:|
| `job_id` | `string` | 0 |
| `relevant_resume_ids` | `list<string>` | 0 |

## Nilai kategorikal

Angka dalam kurung menunjukkan jumlah baris. `years_experience` adalah kolom bilangan bulat dengan nilai 0–12.

| Kolom | Unik | Nilai dan frekuensi |
|---|---:|---|
| `resumes.role` | 24 | Account Executive (381), Associate Product Manager (438), BI Analyst (426), Backend Engineer (456), Business Analyst (422), Business Development Manager (407), Content Marketer (409), Customer Success Associate (384), Customer Support Specialist (388), Data Analyst (404), FP&A Analyst (417), Financial Analyst (433), Full Stack Engineer (423), Junior Accountant (393), Marketing Manager (455), Operations Manager (427), Performance Marketer (392), Product Manager (453), Program Coordinator (394), Project Manager (398), Sales Representative (460), Software Engineer (432), Technical Product Manager (394), Technical Support Specialist (414) |
| `resumes.seniority` | 3 | Junior (3.372), Mid (3.365), Senior (3.263) |
| `resumes.years_experience` | 13 | 0 (1.123), 1 (1.129), 2 (1.757), 3 (700), 4 (671), 5 (666), 6 (1.161), 7 (450), 8 (447), 9 (509), 10 (453), 11 (491), 12 (443) |
| `resumes.industry` | 10 | Cybersecurity (968), E-commerce (1.018), EdTech (967), FinTech (963), Gaming (1.018), Healthcare (964), Logistics (1.012), Retail (1.084), SaaS (1.014), Travel (992) |
| `resumes.education` | 5 | BA (1.965), BSc (2.071), High School (1.953), MBA (2.031), MSc (1.980) |
| `jobs.job_title` | 24 | Account Executive (108), Associate Product Manager (96), BI Analyst (103), Backend Engineer (117), Business Analyst (120), Business Development Manager (92), Content Marketer (106), Customer Success Associate (103), Customer Support Specialist (105), Data Analyst (89), FP&A Analyst (111), Financial Analyst (101), Full Stack Engineer (108), Junior Accountant (118), Marketing Manager (93), Operations Manager (83), Performance Marketer (97), Product Manager (88), Program Coordinator (107), Project Manager (130), Sales Representative (114), Software Engineer (95), Technical Product Manager (104), Technical Support Specialist (112) |
| `jobs.seniority` | 3 | Junior (855), Mid (825), Senior (820) |
| `jobs.industry` | 10 | Cybersecurity (247), E-commerce (219), EdTech (225), FinTech (279), Gaming (241), Healthcare (290), Logistics (248), Retail (237), SaaS (271), Travel (243) |

Ketiga kolom skill bertipe list dan memiliki kosakata unik yang sama, sebanyak **73** nilai per kolom. Nilainya meliputi A/B Testing, Account Management, Accounting, Agile, Analytics, Asana, Budgeting, CI/CD, CRM, Cash Flow, Closing, Communication, Content Marketing, Conversion Optimization, Copywriting, Cross-functional Coordination, Customer Satisfaction, Data Visualization, Databases, Discovery Calls, Docker, Documentation, ETL, Email Marketing, Escalations, Excel, Financial Modeling, Forecasting, Git, Google Ads, Intercom, Java, JavaScript, Jira, KPIs, Landing Pages, Lead Generation, Marketing Analytics, Meta Ads, Negotiation, OOP, Outbound Outreach, PRD, Pandas, Pipeline Management, Power BI, Prioritization, Process Improvement, Product Strategy, Project Planning, Prospecting, Python, REST APIs, Reporting, Risk Management, Roadmap, Root Cause Analysis, SEO, SLA, SQL, Scrum, Stakeholder Communication, Stakeholder Management, Statistics, Tableau, Ticketing, Timeline Management, Troubleshooting, Unit Testing, User Research, Valuation, Variance Analysis, Zendesk.

## Relasi dan validasi

- `resumes.resume_id` mengidentifikasi CV. `jobs.job_id` mengidentifikasi lowongan. `matches.job_id` merujuk ke lowongan dan unik dalam tabel matches. `matches.relevant_resume_ids[]` merujuk ke `resumes.resume_id`. Skema matches hanya memiliki dua kolom itu.
- Daftar `relevant_resume_ids` menyimpan relevansi positif. Dataset tidak menyediakan ID kandidat terpisah, ID match tersendiri, skor, kelas negatif, atau kolom label numerik. Ketiadaan suatu pasangan dari daftar hanya menunjukkan pasangan tersebut tidak tercatat sebagai positif.
- Skill disimpan sebagai teks di `resumes.skills`, `jobs.must_have_skills`, dan `jobs.nice_to_have_skills`. Ketiganya memakai kosakata yang sama. Tidak ditemukan skill kosong atau berulang dalam satu list setelah pemeriksaan kapitalisasi dan spasi tepi. Dataset tidak menyediakan tabel skill atau ID skill tersendiri.

| Pemeriksaan | Hasil |
|---|---:|
| ID duplikat pada resumes, jobs, atau kolom `matches.job_id` | 0 pada masing-masing |
| ID tidak sesuai pola `R_######` atau `J_######` pada kunci dan referensi | 0 |
| Baris matches yang job-nya tidak ditemukan | 0 |
| Jobs tanpa baris matches | 0 |
| Referensi CV yang tidak ditemukan | 0 |
| Jumlah CV yang dirujuk setidaknya sekali | 9.971 |
| CV yang tidak tercantum dalam matches | 29 |
| Referensi positif per job | 30 pada seluruh 2.500 jobs |
| Pasangan `(job_id, resume_id)` | 75.000 unik, 0 duplikat |
| Positif di bawah ambang 60% skill wajib yang dijelaskan kartu dataset | 0 dari 75.000, diverifikasi ulang pada preprocessing |
| Pasangan dengan nilai `role` dan `job_title` sama persis | 24.906 |
| Pasangan dengan nilai `seniority` sama persis | 25.190 |

Untuk memeriksa ambang 60%, spasi tepi dan kapitalisasi diabaikan saat membandingkan himpunan skill secara in-memory. Pembilangnya jumlah skill wajib yang ada pada CV. Penyebutnya jumlah skill wajib pada job. Data dan label sumber tidak diubah. [Aturan matching pada kartu dataset](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic#-ground-truth--matching-quality)

## Sampel aman

Sembilan baris berikut hanya menampilkan kategori dan hitungan. Angka urutan adalah posisi tampilan. ID dan teks bebas tidak ditampilkan. Pemeriksaan pola sederhana pada kolom teks bebas tidak menemukan pola email, URL HTTP(S), atau nomor telepon dalam format yang diuji.

| Dataset | Sampel | Nilai yang ditampilkan |
|---|---:|---|
| Resumes | 1 | Software Engineer, Senior, 12 tahun pengalaman, 7 skill |
| Resumes | 2 | Marketing Manager, Junior, 2 tahun pengalaman, 5 skill |
| Resumes | 3 | Full Stack Engineer, Mid, 6 tahun pengalaman, 6 skill |
| Jobs | 1 | Project Manager, Senior, 3 skill wajib, 1 skill tambahan |
| Jobs | 2 | Customer Success Associate, Senior, 3 skill wajib, 1 skill tambahan |
| Jobs | 3 | FP&A Analyst, Junior, 3 skill wajib, 1 skill tambahan |
| Matches | 1 | 30 referensi CV relevan |
| Matches | 2 | 30 referensi CV relevan |
| Matches | 3 | 30 referensi CV relevan |

## Kelengkapan dan batasan

- **Data inti lengkap** untuk `train`. Kartu dataset menyebut tiga konfigurasi, masing-masing dengan satu shard `train`, dan jumlah barisnya cocok dengan ketiga file lokal. Tree repositori juga mencantumkan `data/resumes-00000-of-00001.parquet`. OID LFS dan hash-nya sama dengan shard resumes sehingga konten itu sudah tersedia lokal.
- **Viewer Hugging Face** melaporkan konfigurasi `default` dengan split `resumes` saja. Inventaris bagian jobs, matches, dan embeddings diverifikasi melalui pohon repositori, kartu dataset, serta hash ketiga shard inti. [API metadata viewer](https://datasets-server.huggingface.co/info?dataset=BrainResearchGroup%2Fcandidate-matching-synthetic)
- **Tidak tersedia split validasi atau uji** di antara shard inti yang dipublikasikan. Data berbahasa Inggris dan sintetis. Semua CV berbagi satu pola `experience_bullets` yang identik. Seluruh jobs berbagi satu isi list `responsibilities` dan satu isi list `requirements`. Label merepresentasikan hasil aturan kesamaan skill yang dipakai oleh pembuat dataset.
- Pohon repositori berisi total **104.250.245 byte** (sekitar 104 MB), termasuk **98.118.952 byte** artefak embedding, satu shard resumes duplikat, notebook, ilustrasi, dan berkas pendukung lain. Tiga shard inti yang unik berjumlah **607.629 byte**. [Pohon repositori](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic/tree/45e73534de4d6e0d86a43855da4404239b4550d0)

### Artefak embedding yang belum diunduh

Embeddings tidak dibutuhkan untuk melengkapi tiga tabel inti. Jika tahap berikutnya membutuhkan vektor siap pakai, repositori menyediakan dua Parquet embedding dan dua array NPY dengan CSV pemetaan ID pendamping. CSV perbandingan model adalah artefak pendukung. Daftar dan ukuran berikut diambil dari API pohon repositori. Isi, skema internal, dan pemetaan baris embedding belum diperiksa. Tidak ada artefak tambahan yang diunduh.

| Path repositori | Byte | Tautan unduh pada revisi yang diperiksa |
|---|---:|---|
| `embeddings/best_job_emb.npy` | 7.680.128 | [Unduh](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic/resolve/45e73534de4d6e0d86a43855da4404239b4550d0/embeddings/best_job_emb.npy) |
| `embeddings/best_resume_emb.npy` | 30.720.128 | [Unduh](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic/resolve/45e73534de4d6e0d86a43855da4404239b4550d0/embeddings/best_resume_emb.npy) |
| `embeddings/embedding_model_comparison.csv` | 303 | [Unduh](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic/resolve/45e73534de4d6e0d86a43855da4404239b4550d0/embeddings/embedding_model_comparison.csv) |
| `embeddings/job_ids.csv` | 22.507 | [Unduh](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic/resolve/45e73534de4d6e0d86a43855da4404239b4550d0/embeddings/job_ids.csv) |
| `embeddings/jobs_embeddings.parquet` | 11.981.374 | [Unduh](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic/resolve/45e73534de4d6e0d86a43855da4404239b4550d0/embeddings/jobs_embeddings.parquet) |
| `embeddings/resume_ids.csv` | 90.010 | [Unduh](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic/resolve/45e73534de4d6e0d86a43855da4404239b4550d0/embeddings/resume_ids.csv) |
| `embeddings/resumes_embeddings.parquet` | 47.624.502 | [Unduh](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic/resolve/45e73534de4d6e0d86a43855da4404239b4550d0/embeddings/resumes_embeddings.parquet) |

## Salinan workspace dan inventaris

Ketiga nama asli dipertahankan di `datasets/raw/incoming/`. Salinan terorganisasi dibuat di lokasi berikut.

- `datasets/raw/resumes/resumes.parquet`
- `datasets/raw/jobs/jobs.parquet`
- `datasets/raw/matches/matches.parquet`

Semua enam salinan telah diverifikasi terhadap SHA-256 file sumber. Hash dan waktu modifikasi ketiga file sumber tetap sama sebelum dan sesudah penyalinan.

- [dataset_sources.csv](../datasets/metadata/dataset_sources.csv) mencatat shard inti, alias resumes, dan tujuh artefak embedding beserta ukuran dan tautannya.
- [dataset_inventory.csv](../datasets/metadata/dataset_inventory.csv) mencatat ketiga file asli, pasangan lokasi salinan, metadata file, dan hasil verifikasi.

## Preprocessing

Pipeline memverifikasi ulang SHA-256 tiga file asli serta enam salinan. Pemeriksaan menemukan 10.000 CV, 2.500 lowongan, dan 75.000 pasangan positif unik tanpa referensi yatim. Hasil normalisasi memuat 73 skill kanonis. Satu kelompok berisi dua lowongan ber-ID berbeda dengan konten utuh identik. Seluruh ID tetap tersedia di keluaran.

Partisi internal berdasarkan deskripsi lowongan terdiri dari 2.015 lowongan train, 249 validasi, dan 236 uji. Tidak ada irisan antarpartisi pada kelompok deskripsi atau job ID. Ada 2.135 CV yang muncul di ketiga partisi. [Hasil dan analisis kebocoran](DATASET_QUALITY_REPORT.md)

- [Panduan pipeline dan CLI](AI_DATA_PIPELINE.md)
- [Laporan validasi](../datasets/metadata/validation_report.json) dan [laporan duplikasi](../datasets/metadata/duplicate_report.json)
- [Kosakata skill](../datasets/metadata/skill_vocabulary.csv) dan [manifest dataset](../datasets/metadata/dataset_manifest.json)
- [Manifest partisi](../datasets/splits/split_manifest.json) dan [visualisasi](../datasets/metadata/visualizations/)
