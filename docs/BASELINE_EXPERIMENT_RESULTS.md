# Hasil eksperimen baseline Resume–Job Matching

Konfigurasi terkunci `e04acf2acd5866f75e7bb6c6a619fbdbcb9c93dbddeb351850f63741af99207e`.
Vectorizer di-fit pada 9,918 CV train dan 2,015 lowongan train. Pool memuat 10,000 CV sintetis.
Semua metrik memakai positif tercatat. Pasangan unjudged mendapat gain nol untuk perhitungan MAP/nDCG dan tetap berstatus unjudged.

## Variasi konfigurasi pada validasi

Pilihan memakai macro Recall@20, kemudian MRR@20 dan urutan YAML. TF-IDF berbobot, bobot skill, dan konstanta RRF ditetapkan dari awal.

| Analyzer | N-gram | Vocabulary | Recall@20 | MRR@20 | Fit (s) | Terpilih |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Word n-gram | 1–1 | 200 | 0.0232 | 0.1063 | 0.520 | Ya |
| Word n-gram | 1–2 | 404 | 0.0222 | 0.1040 | 2.329 |  |
| Word n-gram | 2–2 | 204 | 0.0216 | 0.0956 | 2.000 |  |
| Character n-gram | 3–5 | 2,534 | 0.0240 | 0.1210 | 9.561 | Ya |
| Character n-gram | 2–4 | 2,032 | 0.0229 | 0.1239 | 10.301 |  |

## Validation

Dievaluasi 249 lowongan dalam 24 kelompok.
Pool per lowongan 10,000 CV dengan 7,470 pasangan positif tercatat untuk partisi ini.

| Metode | Recall@5 | Recall@10 | Recall@20 | Recall@50 | Recall@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.0059 | 0.0116 | 0.0253 | 0.0588 | 0.1210 |
| TF-IDF berbobot | 0.0070 | 0.0126 | 0.0228 | 0.0597 | 0.1170 |
| Word n-gram | 0.0058 | 0.0124 | 0.0232 | 0.0545 | 0.1062 |
| Character n-gram | 0.0060 | 0.0122 | 0.0240 | 0.0507 | 0.1067 |
| RRF | 0.0066 | 0.0127 | 0.0230 | 0.0558 | 0.1179 |

| Metode | Hit rate@5 | Hit rate@10 | Hit rate@20 | Hit rate@50 | Hit rate@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.1647 | 0.3052 | 0.5341 | 0.8313 | 0.9639 |
| TF-IDF berbobot | 0.1807 | 0.3133 | 0.4980 | 0.8594 | 0.9598 |
| Word n-gram | 0.1486 | 0.3133 | 0.4940 | 0.8153 | 0.9839 |
| Character n-gram | 0.1647 | 0.3133 | 0.5261 | 0.7992 | 0.9639 |
| RRF | 0.1888 | 0.3373 | 0.5060 | 0.8072 | 0.9759 |

| Metode | MRR@5 | MRR@10 | MRR@20 | MRR@50 | MRR@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.0746 | 0.0933 | 0.1090 | 0.1186 | 0.1206 |
| TF-IDF berbobot | 0.0912 | 0.1082 | 0.1209 | 0.1328 | 0.1344 |
| Word n-gram | 0.0732 | 0.0939 | 0.1063 | 0.1163 | 0.1189 |
| Character n-gram | 0.0872 | 0.1068 | 0.1210 | 0.1295 | 0.1320 |
| RRF | 0.0879 | 0.1078 | 0.1190 | 0.1291 | 0.1318 |

| Metode | MAP@5 | MAP@10 | MAP@20 | MAP@50 | MAP@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.0165 | 0.0109 | 0.0076 | 0.0073 | 0.0104 |
| TF-IDF berbobot | 0.0213 | 0.0134 | 0.0082 | 0.0078 | 0.0105 |
| Word n-gram | 0.0169 | 0.0116 | 0.0074 | 0.0069 | 0.0091 |
| Character n-gram | 0.0191 | 0.0125 | 0.0079 | 0.0069 | 0.0094 |
| RRF | 0.0183 | 0.0120 | 0.0075 | 0.0071 | 0.0101 |

| Metode | nDCG@5 | nDCG@10 | nDCG@20 | nDCG@50 | nDCG@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.0348 | 0.0348 | 0.0370 | 0.0499 | 0.0827 |
| TF-IDF berbobot | 0.0427 | 0.0396 | 0.0364 | 0.0516 | 0.0818 |
| Word n-gram | 0.0346 | 0.0364 | 0.0349 | 0.0468 | 0.0740 |
| Character n-gram | 0.0385 | 0.0379 | 0.0369 | 0.0455 | 0.0750 |
| RRF | 0.0393 | 0.0385 | 0.0357 | 0.0485 | 0.0814 |

| Metode | Positif ditemukan @5/@10/@20/@50/@100 | Pooled Recall@20 |
| --- | --- | ---: |
| Skill | 44 / 87 / 189 / 439 / 904 | 0.0253 |
| TF-IDF berbobot | 52 / 94 / 170 / 446 / 874 | 0.0228 |
| Word n-gram | 43 / 93 / 173 / 407 / 793 | 0.0232 |
| Character n-gram | 45 / 91 / 179 / 379 / 797 | 0.0240 |
| RRF | 49 / 95 / 172 / 417 / 881 | 0.0230 |

## Test

Dievaluasi 236 lowongan dalam 24 kelompok.
Pool per lowongan 10,000 CV dengan 7,080 pasangan positif tercatat untuk partisi ini.

| Metode | Recall@5 | Recall@10 | Recall@20 | Recall@50 | Recall@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.0059 | 0.0112 | 0.0233 | 0.0613 | 0.1196 |
| TF-IDF berbobot | 0.0066 | 0.0133 | 0.0254 | 0.0599 | 0.1148 |
| Word n-gram | 0.0076 | 0.0126 | 0.0244 | 0.0510 | 0.1014 |
| Character n-gram | 0.0073 | 0.0127 | 0.0234 | 0.0508 | 0.0983 |
| RRF | 0.0072 | 0.0124 | 0.0249 | 0.0579 | 0.1178 |

| Metode | Hit rate@5 | Hit rate@10 | Hit rate@20 | Hit rate@50 | Hit rate@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.1695 | 0.2966 | 0.5169 | 0.8644 | 0.9831 |
| TF-IDF berbobot | 0.1822 | 0.3347 | 0.5466 | 0.8559 | 0.9703 |
| Word n-gram | 0.2203 | 0.3347 | 0.5424 | 0.8051 | 0.9322 |
| Character n-gram | 0.1992 | 0.3178 | 0.5297 | 0.7924 | 0.9449 |
| RRF | 0.1992 | 0.3178 | 0.5466 | 0.8220 | 0.9661 |

| Metode | MRR@5 | MRR@10 | MRR@20 | MRR@50 | MRR@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.0840 | 0.1008 | 0.1158 | 0.1270 | 0.1288 |
| TF-IDF berbobot | 0.1032 | 0.1233 | 0.1374 | 0.1473 | 0.1491 |
| Word n-gram | 0.1076 | 0.1236 | 0.1380 | 0.1466 | 0.1484 |
| Character n-gram | 0.1016 | 0.1170 | 0.1309 | 0.1391 | 0.1415 |
| RRF | 0.1049 | 0.1201 | 0.1358 | 0.1446 | 0.1468 |

| Metode | MAP@5 | MAP@10 | MAP@20 | MAP@50 | MAP@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.0176 | 0.0111 | 0.0073 | 0.0074 | 0.0101 |
| TF-IDF berbobot | 0.0222 | 0.0142 | 0.0089 | 0.0082 | 0.0107 |
| Word n-gram | 0.0224 | 0.0137 | 0.0086 | 0.0073 | 0.0097 |
| Character n-gram | 0.0222 | 0.0137 | 0.0084 | 0.0072 | 0.0092 |
| RRF | 0.0227 | 0.0139 | 0.0088 | 0.0080 | 0.0109 |

| Metode | nDCG@5 | nDCG@10 | nDCG@20 | nDCG@50 | nDCG@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.0368 | 0.0348 | 0.0354 | 0.0516 | 0.0822 |
| TF-IDF berbobot | 0.0440 | 0.0425 | 0.0404 | 0.0529 | 0.0817 |
| Word n-gram | 0.0471 | 0.0413 | 0.0394 | 0.0472 | 0.0738 |
| Character n-gram | 0.0456 | 0.0408 | 0.0377 | 0.0464 | 0.0713 |
| RRF | 0.0459 | 0.0407 | 0.0395 | 0.0515 | 0.0831 |

| Metode | Positif ditemukan @5/@10/@20/@50/@100 | Pooled Recall@20 |
| --- | --- | ---: |
| Skill | 42 / 79 / 165 / 434 / 847 | 0.0233 |
| TF-IDF berbobot | 47 / 94 / 180 / 424 / 813 | 0.0254 |
| Word n-gram | 54 / 89 / 173 / 361 / 718 | 0.0244 |
| Character n-gram | 52 / 90 / 166 / 360 / 696 | 0.0234 |
| RRF | 51 / 88 / 176 / 410 / 834 | 0.0249 |

## Ketidakpastian test

Bootstrap berpasangan memakai 2,000 resample pada 24 kelompok deskripsi. Setiap resample menarik kelompok dengan penggantian dan macro-average dihitung atas semua lowongan dalam kelompok yang ditarik.

| Metode | CI 95% Recall@20 | CI 95% MRR@20 |
| --- | --- | --- |
| Skill | [0.0205, 0.0260] | [0.0930, 0.1408] |
| TF-IDF berbobot | [0.0222, 0.0289] | [0.1066, 0.1714] |
| Word n-gram | [0.0221, 0.0267] | [0.1148, 0.1634] |
| Character n-gram | [0.0214, 0.0252] | [0.1037, 0.1564] |
| RRF | [0.0218, 0.0282] | [0.1073, 0.1646] |

| Selisih berpasangan | CI Recall@20 | CI MRR@20 |
| --- | --- | --- |
| char − word | [-0.0030, 0.0007] | [-0.0323, 0.0122] |
| rrf − skill | [-0.0019, 0.0051] | [-0.0073, 0.0497] |
| rrf − tfidf | [-0.0050, 0.0042] | [-0.0362, 0.0315] |

Interval mencerminkan kelompok sintetis yang tersedia. Hasil di luar dataset dan koreksi perbandingan berganda belum diukur.

## Waktu dan memori CPU

| Metode | Persiapan indeks (s) | Skor dan sort (s) | Evaluasi (s) | CSR kandidat (MiB) | Peak RSS sampel (MiB) | Kenaikan peak RSS (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Skill | 0.204 | 0.085 | 0.098 | 0.78 | 302.1 | 10.7 |
| TF-IDF berbobot | 0.698 | 0.292 | 0.306 | 8.50 | 317.6 | 16.4 |
| Word n-gram | 0.408 | 0.263 | 0.277 | 4.69 | 319.4 | 11.9 |
| Character n-gram | 2.524 | 1.645 | 1.658 | 74.43 | 464.9 | 82.9 |
| RRF | 0.000 | 0.585 | 0.598 | 9.28 | 400.4 | 18.4 |

Maksimum 32 lowongan per batch menghasilkan satu matriks skor 2.44 MiB. RSS disampel setiap 5 ms dan mencakup semua indeks serta data yang masih berada di proses. Ukuran CSR mengukur buffer kandidat yang dipakai tiap metode. RRF memakai kembali CSR skill dan TF-IDF serta mengalokasikan peringkat sementara.

## Interpretasi

**TF-IDF berbobot** memiliki Recall@20 tertinggi yang teramati pada test (0.0254). **Word n-gram** memiliki MRR@20 tertinggi (0.1380).
Dari 75,000 pasangan sumber, 0 berada di bawah 60% cakupan skill wajib. Overlap skill sangat berkaitan dengan aturan sumber. Pasangan lain yang memiliki overlap serupa tetap belum dinilai.

Ukuran kelompok test, ikatan skor, dan teks sintetis berulang membatasi inferensi.

## Reload dan visualisasi

Top-100 `J_000000` identik setelah reload pada semua metode.
SHA-256 ranking `41897a1e2f8a5617cce34a35cfa4e04311a942e0879e811765fe7142b3155e7d`.

- [model_comparison](../models/baseline_matching/visualizations/model_comparison.png)
- [recall_at_k](../models/baseline_matching/visualizations/recall_at_k.png)
- [mrr_at_k](../models/baseline_matching/visualizations/mrr_at_k.png)
- [skill_coverage_distribution](../models/baseline_matching/visualizations/skill_coverage_distribution.png)
- [matching_score_distribution](../models/baseline_matching/visualizations/matching_score_distribution.png)
- [runtime_comparison](../models/baseline_matching/visualizations/runtime_comparison.png)
- [top_k_retrieval](../models/baseline_matching/visualizations/top_k_retrieval.png)
