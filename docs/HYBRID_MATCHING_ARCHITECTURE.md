
# Hybrid AI Resume–Job Matching SmartCV AI

Job Matching menganalisis isi CV tersimpan terhadap lowongan yang dimasukkan pengguna. Buka `/dashboard/ai/job-matching` untuk memilih satu CV atau 2–5 CV, memasukkan deskripsi, dan meninjau skill gap, kutipan, serta skor komponen. Indeks 0–100 mengukur kecocokan pada sinyal yang tersedia.

## Arsitektur

| Modul | Tanggung jawab |
| --- | --- |
| `apps/ml/hybrid_matching/semantic.py` | Encoder lokal CPU, representasi per field, embedding riset, validasi dimensi, norma, ID, dan SHA-256 |
| `scoring.py` | Atribut terstruktur, normalisasi min-max dan rank percentile, skor berbobot, serta RRF |
| `service.py` | Pencocokan saat inferensi, deteksi kebutuhan berlabel, skill gap, dan kutipan yang bersumber dari snapshot |
| `evaluation.py` dan `experiment.py` | Seleksi validasi, konfigurasi beku, test, ablation, paired bootstrap, dan profil sumber daya |
| `registry.py` | Bundel vektor leksikal lokal, versi konfigurasi, dan resolusi artefak |
| `apps/api/app/services/cv_matching.py` | Proyeksi snapshot terotorisasi, termasuk hanya bagian dan field yang tampil |
| `apps/web/src/app/dashboard/ai/job-matching/` | Pemilihan CV, status NDJSON, panel hasil, perbandingan, dan tautan ke editor atau repositori |

## Semantic matching

Dua kandidat dipatok berdasarkan revisi dan SHA-256 bobot. MiniLM ditujukan untuk bahasa Inggris, berlisensi Apache 2.0, dan menghasilkan 384 dimensi. Multilingual E5 menghasilkan 384 dimensi, berlisensi MIT, dan mendukung banyak bahasa termasuk Inggris dan Indonesia. E5 memakai `query:` untuk lowongan dan `passage:` untuk CV. MiniLM memakai teks langsung. CPU dipakai untuk seluruh inferensi. [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [Multilingual E5](https://huggingface.co/intfloat/multilingual-e5-small)

Model dibaca dari cache proyek dengan `local_files_only=True`, `trust_remote_code=False`, dan Safetensors. Kandidat dengan bobot atau cache tidak lengkap dilaporkan sebagai tidak tersedia. Weight dan model lain pada cache pengguna berada di luar tahap ini.

Teks dipertahankan sebagai potongan per field. Potongan kosong tidak dikirim ke encoder. Potongan identik per sisi di-encode sekali, termasuk nama skill yang muncul berkali-kali. Potongan dinormalisasi L2, dirata-ratakan dalam field, lalu dinormalisasi ulang. Lima cosine mentah membandingkan judul dengan peran, deskripsi dengan ringkasan, tanggung jawab dengan pengalaman, persyaratan dengan pengalaman, dan skill lowongan dengan skill kandidat. Field kosong menghasilkan sinyal tidak tersedia. Saat inferensi UI, deskripsi dapat dibandingkan dengan pengalaman yang tersimpan jika CV tidak memiliki ringkasan. Pasangan cadangan ini ditandai terpisah dalam hasil. Urutan field, ukuran batch, batas token dan bobot dapat diperiksa di `configs/hybrid_matching.yaml`.

Artefak NumPy float32 menyimpan satu matriks per field dan tipe record. JSON menyimpan urutan ID serta hash berkas. Loader memeriksa revisi, versi representasi, manifest dataset dan split, semua hash, dimensi, dan norma. Kandidat batch 8, 16, dan 32 diukur pada sampel teks unik, lalu batch tercepat dipakai untuk encoding lengkap. Lihat [waktu dan ukuran aktual](HYBRID_EXPERIMENT_RESULTS.md).

## Skill, teks, dan atribut

- **Skill.** Matcher Prompt 14 membandingkan ID unik dari kamus kanonis dengan bobot awal 80/20 untuk wajib dan opsional. Jika salah satu bagian kosong, bobot bagian tersedia dinormalisasi ulang. Hasil mencakup dua cakupan, Jaccard, kebutuhan cocok dan kurang. Nama di luar kosakata terlihat sebagai kebutuhan untuk diverifikasi. Pencocokan saat inferensi memakai nama skill yang terlihat pada snapshot.
- **Sumber kebutuhan.** Skill input manual dilaporkan terpisah. Deteksi otomatis terbatas pada daftar yang diberi penanda seperti `Required skills`, `Persyaratan`, `Optional skills`, dan `Nilai tambah`. Pencocokan memeriksa batas kata dengan kamus yang sama dan mengecualikan negasi yang dikenali. Isian manual diprioritaskan ketika ada tumpang tindih.
- **Leksikal.** TF-IDF berbobot field dan word unigram memakai vectorizer Prompt 14 yang sudah di-fit pada train. Keduanya ditampilkan untuk inspeksi. Setiap kombinasi memakai satu kanal leksikal agar field yang sama tidak dihitung dua kali dalam bobot fusion. Character n-gram tersedia di laporan pembanding baseline.
- **Terstruktur.** Kategori seniority, industri, dan peran dinormalisasi lalu dibandingkan secara persis. Tahun pengalaman hanya dievaluasi jika lowongan memuat minimum atau rentang eksplisit dan CV punya angka terstruktur. Atribut yang tidak dapat dibandingkan dilaporkan tidak tersedia. Pendidikan tersedia pada representasi teks bila tercatat, tanpa aturan persamaan gelar.

## Fusion dan evaluasi

Validasi memilih konfigurasi semantic-only per encoder, encoder terbaik, lalu konfigurasi untuk Semantic+Skill, Semantic+Lexical, Semantic+Skill+Lexical, dan Full Hybrid. Grid mencakup beberapa bobot field dan fusion, normalisasi min-max dan persentil per lowongan, serta pilihan kanal leksikal. Skor konstan dinormalkan ke 0,5. Nilai yang tidak tersedia tidak ikut penyebut bobot. RRF menggunakan peringkat stabil menurut ID, identitas kanal, dan `k=60`. Empat kombinasi RRF diukur, termasuk skill+TF-IDF sebagai pemeriksaan pembanding. [Makalah RRF](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf)

Full Hybrid juga diuji empat kali dengan masing-masing satu komponen dikeluarkan dari konfigurasi beku. Perbandingan memakai Recall, Hit Rate, MRR, MAP, dan nDCG pada K 5, 10, 20, 50, dan 100. Test memakai 236 lowongan dalam 24 kelompok terisolasi, 7.080 positif tercatat dan 10.000 kandidat. CV yang sama dapat muncul di partisi lain. Pasangan tanpa penilaian tetap unjudged, dan gain MAP/nDCG mencerminkan positif tercatat. Paired bootstrap mengambil ulang kelompok deskripsi dan tidak menambah ukuran sampel independen.

Untuk UI, indeks pasangan memakai skala tetap agar skor CV yang sama tidak bergeser ketika pengguna menambah CV pembanding. Cosine semantik mentah disimpan dan dipetakan ke 0–1 lewat `(cosine + 1)/2`. Skill, lexical, dan structured sudah berskala 0–1. Bobot Full Hybrid hasil validasi dinormalisasi ulang atas komponen tersedia. Normalisasi per lowongan dan RRF digunakan dalam benchmark retrieval, sedangkan indeks UI tetap dapat dihitung untuk satu CV. Kecocokan teks, skill, dan atribut tidak mengukur kemungkinan hasil rekrutmen.

## API dan kepemilikan

| Endpoint | Masukan |
| --- | --- |
| `GET /api/v1/ai/matching/models` | Sesi valid untuk metadata encoder lokal |
| `POST /api/v1/ai/matching/analyze` | `cv_id`, `job_description`, serta `job_title`, `required_skills` dan `optional_skills` opsional |
| `POST /api/v1/ai/matching/compare-cvs` | `selected_cv_ids` berisi 2–5 ID unik, serta field lowongan yang sama |

Seluruh rute memakai akun aktif. CV Builder memverifikasi kepemilikan dan mengambil snapshot tersimpan dengan bagian terlihat. Override yang tersimpan dan field tersembunyi dihormati. Analisis tidak membaca entri repositori terbaru atau mengambil CV lain secara otomatis. Pengguna kembali ke editor untuk perubahan manual. Kutipan pengalaman berasal dari CV tersebut dan diurutkan oleh cosine terhadap tanggung jawab atau teks lowongan. Bukti skill menunjukkan field snapshot yang mendukung kecocokan kamus.

Permintaan dibatasi 128 KiB, deskripsi sampai 12.000 karakter, dan satu inferensi bersamaan per proses. Hasil berstatus `Cache-Control: no-store`. Klien meminta NDJSON untuk tahap inferensi aktual. Inferensi hanya membaca artefak model lokal. Embedding CV pengguna tinggal di memori permintaan dan tidak dimasukkan ke data, log, model cache, atau database riset. Fitur memakai skema yang sudah ada.

## Menjalankan benchmark

```powershell
$py = '.\apps\api\.venv\Scripts\python.exe'
& $py scripts/run_hybrid_matching.py embed --model minilm
& $py scripts/run_hybrid_matching.py embed --model e5
& $py scripts/run_hybrid_matching.py validation
& $py scripts/run_hybrid_matching.py test
& $py scripts/run_hybrid_matching.py report
```

Jalankan perintah dari root proyek. `compare --reuse-embeddings` menjalankan rangkaian yang sama dengan cache yang tersedia. Bobot terverifikasi dapat ditempatkan di `models/hybrid_matching/semantic/<key>-<12 karakter revisi>/` bersama file tokenizer dan konfigurasi dari revisi yang sama. Model aktif dipublikasikan setelah test dan verifikasi reload. Model Prompt 14 dipakai melalui bundel leksikal salinan yang menyimpan identitas baseline aslinya. Semua keluaran eksperimen berada di `models/hybrid_matching/`.

## Keterbatasan

Representasi semantik memotong narasi panjang untuk mengendalikan biaya CPU. Pencocokan sebagian hubungan yang tersurat dapat melewatkan sinonim, istilah baru, atau syarat di luar heading yang didukung. Keterangan terstruktur dapat tidak tersedia di CV tertentu. Evaluasi saat ini menggunakan teks sintetis berbahasa Inggris dengan pola berulang, kelompok test terbatas, dan tanpa label relevansi lengkap.
