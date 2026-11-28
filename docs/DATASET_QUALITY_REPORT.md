# Laporan kualitas dataset SmartCV AI

Dataset `BrainResearchGroup/candidate-matching-synthetic` memakai lisensi **MIT**.
Revisi sumber yang tercatat `45e73534de4d6e0d86a43855da4404239b4550d0`.
[Kartu dataset](https://huggingface.co/datasets/BrainResearchGroup/candidate-matching-synthetic)

## Integritas dan skema

| Tabel | Baris | Kolom | ID unik | Null tingkat atas | Duplikat baris utuh | SHA-256 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| jobs | 2.500 | 9 | 2.500 | 0 | 0 | `c13d7c7e0ab510e81117974027de1364f973a27b3cacc8fabfbd8851c352c871` |
| matches | 2.500 | 2 | 2.500 | 0 | 0 | `dab24e40948b2da348c6df7072b5b5fe3bb6ef8cab335f88eef5d5667ee79a92` |
| resumes | 10.000 | 9 | 10.000 | 0 | 0 | `4a25add9c3a620c4c396e867063e390fc8084f9b53ed8135def049303a29d7a4` |

Hash diverifikasi untuk 9 berkas (asli, incoming, dan raw terorganisasi). Validasi menghasilkan 0 error dan 0 peringatan.

### jobs

| Kolom | Tipe Arrow | Null |
| --- | --- | ---: |
| `job_id` | `string` | 0 |
| `job_title` | `string` | 0 |
| `seniority` | `string` | 0 |
| `industry` | `string` | 0 |
| `must_have_skills` | `list<element: string>` | 0 |
| `nice_to_have_skills` | `list<element: string>` | 0 |
| `description` | `string` | 0 |
| `responsibilities` | `list<element: string>` | 0 |
| `requirements` | `list<element: string>` | 0 |

### matches

| Kolom | Tipe Arrow | Null |
| --- | --- | ---: |
| `job_id` | `string` | 0 |
| `relevant_resume_ids` | `list<element: string>` | 0 |

### resumes

| Kolom | Tipe Arrow | Null |
| --- | --- | ---: |
| `resume_id` | `string` | 0 |
| `role` | `string` | 0 |
| `seniority` | `string` | 0 |
| `years_experience` | `int64` | 0 |
| `industry` | `string` | 0 |
| `education` | `string` | 0 |
| `skills` | `list<element: string>` | 0 |
| `summary` | `string` | 0 |
| `experience_bullets` | `list<element: string>` | 0 |

### Struktur list

| Tabel dan kolom | Panjang minimum–maksimum | List null | List kosong | Elemen null | Elemen kosong |
| --- | --- | ---: | ---: | ---: | ---: |
| `jobs.must_have_skills` | 3–5 | 0 | 0 | 0 | 0 |
| `jobs.nice_to_have_skills` | 1–1 | 0 | 0 | 0 | 0 |
| `jobs.requirements` | 3–3 | 0 | 0 | 0 | 0 |
| `jobs.responsibilities` | 3–3 | 0 | 0 | 0 | 0 |
| `matches.relevant_resume_ids` | 30–30 | 0 | 0 | 0 | 0 |
| `resumes.experience_bullets` | 3–3 | 0 | 0 | 0 | 0 |
| `resumes.skills` | 5–8 | 0 | 0 | 0 | 0 |

## Duplikasi

Terdapat **240** kelompok deskripsi lowongan yang dinormalisasi. Sebanyak 240 kelompok memiliki lebih dari satu ID, dengan 2.260 baris di luar perwakilan pertama dan ukuran maksimum 23.
- resumes memiliki 0 kelompok identik setelah ID dikeluarkan, dengan 0 baris tambahan.
- jobs memiliki 1 kelompok identik setelah ID dikeluarkan, dengan 1 baris tambahan.

Seluruh ID valid dipertahankan. Laporan JSON mencatat jenis duplikasi, hash, dan ID.

## Relasi dan pasangan positif

- **75.000** pasangan unik berlabel `1` dari daftar relevansi sumber.
- 0 job yatim, 0 CV yatim, dan 0 referensi pasangan positif berulang.
- 9.971 CV terhubung dan 29 CV tanpa penilaian positif pada sumber. 0 lowongan tidak memiliki baris matches.
- Distribusi pasangan per lowongan: 30 positif pada 2.500 lowongan.
- Pasangan di luar daftar relevansi berstatus unjudged. Label positif hanya diberikan pada relasi yang tercatat.

## Statistik CV, lowongan, dan skill

Data mencakup 24 peran CV dan 24 judul lowongan.
Pengalaman berada pada rentang 0–12 tahun dengan rata-rata 4.63 tahun.
Kosakata berisi **73** skill kanonis dan 0 alias yang ditinjau.

| Sumber | Ejaan unik sebelum normalisasi | Skill kanonis unik | Kemunculan |
| --- | ---: | ---: | ---: |
| `skills` | 73 | 73 | 64.888 |
| `must_have_skills` | 73 | 73 | 9.993 |
| `nice_to_have_skills` | 73 | 73 | 2.500 |

## Partisi internal dan kebocoran

Seluruh input berasal dari split `train` sumber. Partisi internal memakai seed **42** dan mengelompokkan lowongan berdasarkan deskripsi yang dinormalisasi.

| Partisi | Kelompok job | Job | Bagian job | Pasangan positif | CV unik |
| --- | ---: | ---: | ---: | ---: | ---: |
| train | 192 | 2.015 | 80.60% | 60.450 | 9.918 |
| validation | 24 | 249 | 9.96% | 7.470 | 4.889 |
| test | 24 | 236 | 9.44% | 7.080 | 4.606 |

| Irisan | Kelompok job | Job ID | CV ID |
| --- | ---: | ---: | ---: |
| Ketiga partisi | 0 | 0 | 2.135 |
| train ∩ test | 0 | 0 | 4.575 |
| train ∩ validation | 0 | 0 | 4.858 |
| validation ∩ test | 0 | 0 | 2.144 |

Partisi ini mengukur generalisasi terhadap deskripsi lowongan baru. CV dapat muncul di lebih dari satu partisi, sehingga evaluasi kandidat baru memerlukan rancangan terpisah.

## Keterbatasan dan tindak lanjut

- Dataset sintetis berbahasa Inggris. Terdapat 1 pola bullet pengalaman, 1 pola tanggung jawab, dan 1 pola persyaratan unik pada data ini.
- Positif mengikuti definisi relevansi sumber. Evaluasi negatif memerlukan penilaian tersendiri.
- Gunakan snapshot ini sebagai bahan uji parsing dan ekstraksi skill. Buat evaluasi kandidat baru secara terpisah apabila dibutuhkan.

## Visualisasi

- [resume experience](../datasets/metadata/visualizations/resume_experience.png)
- [skill frequency](../datasets/metadata/visualizations/skill_frequency.png)
- [required job skills](../datasets/metadata/visualizations/required_job_skills.png)
- [positives per job](../datasets/metadata/visualizations/positives_per_job.png)
- [resumes by split](../datasets/metadata/visualizations/resumes_by_split.png)
- [jobs by split](../datasets/metadata/visualizations/jobs_by_split.png)
