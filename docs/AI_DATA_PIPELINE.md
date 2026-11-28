# Pipeline data AI SmartCV AI

Pipeline CPU ini menyiapkan dataset riset sintetis untuk pekerjaan parsing CV, ekstraksi skill, dan analisis lowongan. Input yang dipakai adalah tiga shard inti `train` dari Candidate-Job Matching Synthetic Dataset. Inventaris lokal mencatat revisi `45e73534de4d6e0d86a43855da4404239b4550d0` dan lisensi MIT. [Kartu dataset](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic)

## Arsitektur dan input

| Modul | Peran |
| --- | --- |
| `apps/ml/settings.py` | Memuat YAML, membatasi lokasi output, memvalidasi aturan normalisasi dan split |
| `apps/ml/ingestion.py` | Mencocokkan inventaris dengan metadata sumber, memverifikasi hash, dan memuat Parquet dengan skema Arrow |
| `apps/ml/validation.py` | Memeriksa field wajib, ID, nilai null, list, duplikasi baris, dan relasi |
| `apps/ml/text.py` dan `apps/ml/skills.py` | Membuat bentuk teks pembanding dan kosakata skill kanonis |
| `apps/ml/preprocessing.py` | Menulis kolom tambahan, membuat kelompok deskripsi, dan meratakan relasi positif |
| `apps/ml/splitting.py` | Membagi kelompok lowongan dan menghitung irisan antarpartisi |
| `apps/ml/artifacts.py` dan `apps/ml/runner.py` | Mengatur tahapan, validasi lineage, penulisan atomik per file, dan manifest |
| `apps/ml/reporting.py` dan `apps/ml/visualizations.py` | Membuat laporan Markdown dan enam figur Matplotlib |

| Input | Kunci | Skema inti |
| --- | --- | --- |
| `resumes.parquet` | `resume_id` | `role`, `seniority`, `industry`, `education`, `summary` bertipe string. `years_experience` bertipe int64. `skills` dan `experience_bullets` bertipe list string. |
| `jobs.parquet` | `job_id` | `job_title`, `seniority`, `industry`, `description` bertipe string. `must_have_skills`, `nice_to_have_skills`, `responsibilities`, `requirements` bertipe list string. |
| `matches.parquet` | `job_id` | `relevant_resume_ids` bertipe list string yang merujuk ke CV. |

Sumber fisik berada di `datasets/raw/`. Pipeline memerlukan kesesuaian ukuran dan SHA-256 dari setiap file asli, file incoming, dan salinan raw terorganisasi dengan inventaris. Audit, normalisasi, dan publikasi artefak menggunakan workspace itu saja. Konfigurasi dataset tidak terhubung ke API atau basis data aplikasi. Lihat [audit sumber](DATASET_DOCUMENTATION.md).

## Validasi dan transformasi

- CV, lowongan, dan matches memiliki identifier yang diperiksa pola dan keunikannya. Field wajib, pola ID, dan rentang tahun pengalaman ditangani melalui aturan dalam YAML. Tahun pengalaman yang tersedia berada dalam batas yang dikonfigurasi.
- Kolom tambahan dari input tetap ikut tersimpan. Field opsional yang null tetap null. Jika skema atau record wajib bermasalah, pipeline menghasilkan diagnosis dan mengembalikan status nonzero. `validation_report.json` mencatat kode, tabel, nomor baris, field, dan ID atau referensi yang relevan.
- Kolom asli dipertahankan. Kolom `*_normalized` memakai NFC, penyeragaman akhir baris, perapian whitespace, dan pembersihan karakter kontrol sesuai YAML. Kapitalisasi dalam teks naratif dipertahankan. Tanda seperti `C++`, `C#`, `.NET`, `Node.js`, `CI/CD`, serta angka tetap tersedia.
- Skill dinormalisasi dengan casefold dan deduplikasi dalam list hasil. Kolom asli tetap memuat seluruh ejaan. ID skill diturunkan dari SHA-256 kunci kanonis. CSV menyimpan ejaan asli sebagai array JSON, status pemetaan, dan kemunculan dari CV, skill wajib, dan skill opsional. Frekuensi menghitung setiap kemunculan sumber.
- Alias opsional memerlukan CSV yang telah ditinjau, dengan header `alias,canonical_name` dan path di `skills.reviewed_aliases`. Alias dan target harus ditemukan pada data, dan alias harus langsung mengarah ke nama kanonis. Data saat ini menggunakan pemetaan `exact` dari casefold dan whitespace.
- Satu baris per referensi tercatat menghasilkan `job_id`, `resume_id`, `relevance_label=1`, `source=original_dataset`, `judgment_status=positive` serta `split` setelah partisi. Pasangan yang tidak dinilai tetap berstatus unjudged di luar tabel positif. Input yang memuat status unjudged ditolak oleh tahap pembagian positif.

## Pembagian dan kebocoran

Kunci kelompok lowongan adalah SHA-256 deskripsi setelah Unicode, perapian whitespace, dan casefold. Nilai perbandingan mengabaikan format baris serta kapitalisasi sehingga deskripsi yang sama tetap berada pada partisi yang sama. Baris asli dengan ID berbeda tetap dipertahankan, termasuk lowongan dengan konten utuh identik.

Kelompok diurutkan secara deterministik, diacak dengan seed 42, lalu dialokasikan dengan proporsi target 80/10/10 terhadap jumlah kelompok. Algoritme menyediakan satu kelompok berpasangan positif pada setiap partisi dan mengalokasikan sisanya berdasarkan kuota kelompok. Proporsi baris lowongan dapat bergeser mengikuti ukuran kelompok. Semua pasangan milik job ikut ke partisi kelompoknya.

Partisi train, validation, dan test berasal dari `train` yang diterbitkan sumber. `split_manifest.json` mencatat jumlah baris, jumlah job dan CV unik, dan irisan job ID, kelompok deskripsi, serta resume ID. Evaluasi utamanya adalah generalisasi terhadap deskripsi pekerjaan baru. Evaluasi kandidat baru memerlukan pembagian terpisah karena beberapa CV muncul di beberapa partisi. Deskripsi yang berbeda dengan makna serupa belum dikelompokkan berdasarkan kemiripan semantik.

## Menjalankan dari root proyek

Pakai PowerShell dari `D:\Projek CV\smartcv-ai` atau lokasi clone yang setara. Bila lingkungan belum dilengkapi, tambahkan paket pipeline ke virtual environment yang sama.

```powershell
$mlPython = '.\apps\api\.venv\Scripts\python.exe'
& $mlPython -m pip install -r apps/ml/requirements.txt
& $mlPython scripts/run_dataset_pipeline.py run-all
```

Untuk menjalankan tahapan satu per satu.

```powershell
& $mlPython scripts/run_dataset_pipeline.py inspect
& $mlPython scripts/run_dataset_pipeline.py validate
& $mlPython scripts/run_dataset_pipeline.py preprocess
& $mlPython scripts/run_dataset_pipeline.py split
& $mlPython scripts/run_dataset_pipeline.py report
```

`--config configs/dataset_pipeline.yaml` memilih konfigurasi default secara eksplisit. Pada komputer lain, sesuaikan lokasi file asli dalam inventaris dan lokasi relatif salinan jika perlu, lalu cocokkan hash sumber. `split` membaca keluaran `preprocess` yang terverifikasi. `report` memerlukan kedua manifest tahap sebelumnya. `run-all` memakai hasil dalam memori untuk pembagian awal dan memvalidasi artefak sebelum membuat laporan.

Pipeline memakai lock per lokasi output. Setiap artefak ditulis ke file sementara di direktorinya sebelum penggantian atomik. Manifest tahap diterbitkan setelah file tahap siap. Tahapan lanjutan memeriksa hash berkas dan fingerprint input sebelumnya agar perubahan input atau kegagalan yang menyisakan artefak campuran terdeteksi. Pada lingkungan dan konfigurasi yang sama, manifest dapat dibandingkan setelah pengulangan.

## Inventaris keluaran

| Direktori | Artefak |
| --- | --- |
| `datasets/interim/` | `positive_pairs.parquet`, `preprocess_manifest.json` |
| `datasets/processed/` | `resumes.parquet`, `jobs.parquet`, `positive_pairs.parquet` |
| `datasets/splits/` | `train.parquet`, `validation.parquet`, `test.parquet`, `job_assignments.parquet`, `split_manifest.json` |
| `datasets/metadata/` | `inspection_report.json`, `validation_report.json`, `duplicate_report.json`, `skill_vocabulary.csv`, `dataset_manifest.json` |
| `datasets/metadata/visualizations/` | `resume_experience.png`, `skill_frequency.png`, `required_job_skills.png`, `positives_per_job.png`, `resumes_by_split.png`, `jobs_by_split.png` |
| `docs/` | [DATASET_QUALITY_REPORT.md](DATASET_QUALITY_REPORT.md) |

Manifest akhir mencakup revisi, lisensi, hash, ukuran, skema, dan jumlah baris yang relevan, beserta versi Python, PyArrow, PyYAML, NumPy, dan Matplotlib. Path keluaran relatif terhadap root. `dataset_manifest.json` memuat hash artefak lainnya.

## Pemakaian oleh Resume Parser

Modul `apps/ml/resume_parsing/` memakai `datasets/metadata/skill_vocabulary.csv` untuk mencocokkan skill berdasarkan nama dan varian yang tercatat. Evaluasi membaca ringkasan dan bullet pengalaman dari Parquet sintetis terproses. Daftar skill terstruktur dipakai sebagai referensi lemah. Dokumen unggahan pengguna diproses terpisah dari pipeline dataset riset. [Panduan Resume Parser dan hasil evaluasi](RESUME_PARSING.md)

## Verifikasi

```powershell
& $mlPython -m pytest apps/ml/tests -q
& $mlPython -m ruff check --config apps/api/pyproject.toml apps/ml scripts/run_dataset_pipeline.py
& $mlPython -m compileall -q apps/ml scripts/run_dataset_pipeline.py
```

Pengujian integrasi memakai dataset riset yang ada, menghasilkan keluaran di direktori sementara, dan membandingkan hasil CLI per tahap dengan `run-all`. Keterbatasan sumber, hasil agregat, dan angka partisi dicatat di [laporan kualitas dataset](DATASET_QUALITY_REPORT.md).
