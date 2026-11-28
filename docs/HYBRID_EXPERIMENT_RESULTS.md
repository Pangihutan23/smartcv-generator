# Hasil eksperimen Hybrid AI Resume–Job Matching

Versi beku `ec30bf158515d5718579a35a8a3343b6cc52f33704d32aea59d520cbbeecf20c`. Encoder terpilih **minilm**.
Full Hybrid memakai `rank`, kanal leksikal `tfidf`, dan bobot {'lexical': 0.3, 'semantic': 0.2, 'skill': 0.45, 'structured': 0.05}.

Test mencakup 236 lowongan dan 7,080 pasangan positif tercatat pada pool 10,000 CV.
Semua metrik bersifat observed-positive. Pasangan lain tetap unjudged. Gain pada MAP/nDCG dibangun dari label positif yang tersedia.

Recall@20 tertinggi teramati pada **Semantic MiniLM**. MRR@20 tertinggi pada **Hybrid RRF** dan Recall@100 tertinggi pada **Without lexical**.
Selisih Recall@20 Full Hybrid terhadap baseline TF-IDF -0.0013 dengan CI 95% [-0.0066, 0.0041]. Selisih Hybrid RRF terhadap baseline RRF +0.0007 dengan CI 95% [-0.0016, 0.0030].

## Validasi dan konfigurasi

Aturan seleksi memakai macro Recall@20, kemudian MRR@20 dan urutan grid.
| Model | Grid / konfigurasi | Recall@20 | MRR@20 | Terpilih |
| --- | --- | ---: | ---: | --- |
| e5 | Field 0 | 0.0190 | 0.1008 |  |
| e5 | Field 1 | 0.0221 | 0.1096 | Ya |
| e5 | Field 2 | 0.0190 | 0.1032 |  |
| minilm | Field 0 | 0.0218 | 0.1038 |  |
| minilm | Field 1 | 0.0229 | 0.1018 | Ya |
| minilm | Field 2 | 0.0221 | 0.1047 |  |
| Full Hybrid | minmax / 0 / tfidf | 0.0238 | 0.1199 |  |
| Full Hybrid | minmax / 0 / word | 0.0232 | 0.1094 |  |
| Full Hybrid | minmax / 1 / tfidf | 0.0220 | 0.1129 |  |
| Full Hybrid | minmax / 1 / word | 0.0238 | 0.1069 |  |
| Full Hybrid | minmax / 2 / tfidf | 0.0241 | 0.1169 |  |
| Full Hybrid | minmax / 2 / word | 0.0230 | 0.1107 |  |
| Full Hybrid | rank / 0 / tfidf | 0.0220 | 0.1101 |  |
| Full Hybrid | rank / 0 / word | 0.0216 | 0.1101 |  |
| Full Hybrid | rank / 1 / tfidf | 0.0241 | 0.1182 | Ya |
| Full Hybrid | rank / 1 / word | 0.0237 | 0.1095 |  |
| Full Hybrid | rank / 2 / tfidf | 0.0217 | 0.1127 |  |
| Full Hybrid | rank / 2 / word | 0.0220 | 0.1155 |  |
| Semantic + Lexical | minmax / 0 / tfidf | 0.0244 | 0.1099 |  |
| Semantic + Lexical | minmax / 0 / word | 0.0226 | 0.1025 |  |
| Semantic + Lexical | minmax / 1 / tfidf | 0.0242 | 0.1074 |  |
| Semantic + Lexical | minmax / 1 / word | 0.0225 | 0.1054 |  |
| Semantic + Lexical | minmax / 2 / tfidf | 0.0242 | 0.1020 |  |
| Semantic + Lexical | minmax / 2 / word | 0.0228 | 0.1001 |  |
| Semantic + Lexical | rank / 0 / tfidf | 0.0241 | 0.1095 |  |
| Semantic + Lexical | rank / 0 / word | 0.0233 | 0.1041 |  |
| Semantic + Lexical | rank / 1 / tfidf | 0.0245 | 0.1168 | Ya |
| Semantic + Lexical | rank / 1 / word | 0.0229 | 0.1025 |  |
| Semantic + Lexical | rank / 2 / tfidf | 0.0240 | 0.1121 |  |
| Semantic + Lexical | rank / 2 / word | 0.0226 | 0.1045 |  |
| Semantic + Skill | minmax / 0 / - | 0.0221 | 0.1046 |  |
| Semantic + Skill | minmax / 1 / - | 0.0220 | 0.1043 |  |
| Semantic + Skill | minmax / 2 / - | 0.0217 | 0.1027 |  |
| Semantic + Skill | rank / 0 / - | 0.0229 | 0.1058 | Ya |
| Semantic + Skill | rank / 1 / - | 0.0222 | 0.1049 |  |
| Semantic + Skill | rank / 2 / - | 0.0228 | 0.1048 |  |
| Semantic + Skill + Lexical | minmax / 0 / tfidf | 0.0221 | 0.1125 |  |
| Semantic + Skill + Lexical | minmax / 0 / word | 0.0230 | 0.1058 |  |
| Semantic + Skill + Lexical | minmax / 1 / tfidf | 0.0225 | 0.1107 |  |
| Semantic + Skill + Lexical | minmax / 1 / word | 0.0245 | 0.1071 | Ya |
| Semantic + Skill + Lexical | minmax / 2 / tfidf | 0.0225 | 0.1063 |  |
| Semantic + Skill + Lexical | minmax / 2 / word | 0.0236 | 0.1056 |  |
| Semantic + Skill + Lexical | rank / 0 / tfidf | 0.0221 | 0.1103 |  |
| Semantic + Skill + Lexical | rank / 0 / word | 0.0230 | 0.1109 |  |
| Semantic + Skill + Lexical | rank / 1 / tfidf | 0.0222 | 0.1160 |  |
| Semantic + Skill + Lexical | rank / 1 / word | 0.0236 | 0.1085 |  |
| Semantic + Skill + Lexical | rank / 2 / tfidf | 0.0224 | 0.1100 |  |
| Semantic + Skill + Lexical | rank / 2 / word | 0.0229 | 0.1113 |  |

Metrik semua metode terpilih pada validasi tersedia di JSON.

## Test dan ablation

| Model | Recall@5 | Recall@10 | Recall@20 | Recall@50 | Recall@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline char | 0.0073 | 0.0127 | 0.0234 | 0.0508 | 0.0983 |
| Baseline RRF | 0.0072 | 0.0124 | 0.0249 | 0.0579 | 0.1178 |
| Baseline skill | 0.0059 | 0.0112 | 0.0233 | 0.0613 | 0.1196 |
| Baseline TF-IDF | 0.0066 | 0.0133 | 0.0254 | 0.0599 | 0.1148 |
| Baseline word | 0.0076 | 0.0126 | 0.0244 | 0.0510 | 0.1014 |
| Full Hybrid | 0.0059 | 0.0130 | 0.0242 | 0.0585 | 0.1177 |
| Hybrid RRF | 0.0076 | 0.0141 | 0.0256 | 0.0596 | 0.1126 |
| Rrf skill semantic | 0.0078 | 0.0134 | 0.0264 | 0.0583 | 0.1189 |
| Rrf skill tfidf | 0.0072 | 0.0124 | 0.0249 | 0.0579 | 0.1178 |
| Rrf tfidf semantic | 0.0075 | 0.0140 | 0.0263 | 0.0588 | 0.1109 |
| Semantic E5 | 0.0076 | 0.0141 | 0.0239 | 0.0493 | 0.1049 |
| Semantic + Lexical | 0.0078 | 0.0141 | 0.0266 | 0.0597 | 0.1151 |
| Semantic MiniLM | 0.0071 | 0.0150 | 0.0281 | 0.0593 | 0.1090 |
| Semantic + Skill | 0.0085 | 0.0147 | 0.0261 | 0.0589 | 0.1174 |
| Semantic + Skill + Lexical | 0.0072 | 0.0136 | 0.0246 | 0.0606 | 0.1155 |
| Without lexical | 0.0056 | 0.0120 | 0.0240 | 0.0585 | 0.1202 |
| Without semantic | 0.0054 | 0.0121 | 0.0229 | 0.0585 | 0.1174 |
| Without skill | 0.0066 | 0.0143 | 0.0257 | 0.0548 | 0.1035 |
| Without structured | 0.0081 | 0.0136 | 0.0251 | 0.0579 | 0.1194 |

| Model | Hit Rate@5 | Hit Rate@10 | Hit Rate@20 | Hit Rate@50 | Hit Rate@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline char | 0.1992 | 0.3178 | 0.5297 | 0.7924 | 0.9449 |
| Baseline RRF | 0.1992 | 0.3178 | 0.5466 | 0.8220 | 0.9661 |
| Baseline skill | 0.1695 | 0.2966 | 0.5169 | 0.8644 | 0.9831 |
| Baseline TF-IDF | 0.1822 | 0.3347 | 0.5466 | 0.8559 | 0.9703 |
| Baseline word | 0.2203 | 0.3347 | 0.5424 | 0.8051 | 0.9322 |
| Full Hybrid | 0.1695 | 0.3220 | 0.5042 | 0.8220 | 0.9619 |
| Hybrid RRF | 0.2076 | 0.3602 | 0.5466 | 0.8432 | 0.9619 |
| Rrf skill semantic | 0.2203 | 0.3347 | 0.5381 | 0.8390 | 0.9661 |
| Rrf skill tfidf | 0.1992 | 0.3178 | 0.5466 | 0.8220 | 0.9661 |
| Rrf tfidf semantic | 0.2076 | 0.3517 | 0.5678 | 0.8686 | 0.9534 |
| Semantic E5 | 0.2203 | 0.3856 | 0.5424 | 0.8136 | 0.9492 |
| Semantic + Lexical | 0.2119 | 0.3559 | 0.5720 | 0.8644 | 0.9576 |
| Semantic MiniLM | 0.2034 | 0.3644 | 0.6102 | 0.8475 | 0.9703 |
| Semantic + Skill | 0.2415 | 0.3517 | 0.5339 | 0.8432 | 0.9703 |
| Semantic + Skill + Lexical | 0.2076 | 0.3390 | 0.5254 | 0.8432 | 0.9619 |
| Without lexical | 0.1568 | 0.3008 | 0.5000 | 0.8432 | 0.9619 |
| Without semantic | 0.1525 | 0.2924 | 0.4873 | 0.8263 | 0.9534 |
| Without skill | 0.1822 | 0.3559 | 0.5678 | 0.8305 | 0.9788 |
| Without structured | 0.2161 | 0.3432 | 0.5254 | 0.8178 | 0.9703 |

| Model | MRR@5 | MRR@10 | MRR@20 | MRR@50 | MRR@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline char | 0.1016 | 0.1170 | 0.1309 | 0.1391 | 0.1415 |
| Baseline RRF | 0.1049 | 0.1201 | 0.1358 | 0.1446 | 0.1468 |
| Baseline skill | 0.0840 | 0.1008 | 0.1158 | 0.1270 | 0.1288 |
| Baseline TF-IDF | 0.1032 | 0.1233 | 0.1374 | 0.1473 | 0.1491 |
| Baseline word | 0.1076 | 0.1236 | 0.1380 | 0.1466 | 0.1484 |
| Full Hybrid | 0.0837 | 0.1034 | 0.1157 | 0.1261 | 0.1282 |
| Hybrid RRF | 0.1132 | 0.1338 | 0.1466 | 0.1561 | 0.1581 |
| Rrf skill semantic | 0.1073 | 0.1224 | 0.1366 | 0.1466 | 0.1485 |
| Rrf skill tfidf | 0.1049 | 0.1201 | 0.1358 | 0.1446 | 0.1468 |
| Rrf tfidf semantic | 0.0912 | 0.1102 | 0.1250 | 0.1349 | 0.1362 |
| Semantic E5 | 0.0989 | 0.1207 | 0.1313 | 0.1399 | 0.1420 |
| Semantic + Lexical | 0.0984 | 0.1171 | 0.1314 | 0.1407 | 0.1421 |
| Semantic MiniLM | 0.0911 | 0.1115 | 0.1287 | 0.1362 | 0.1380 |
| Semantic + Skill | 0.1129 | 0.1273 | 0.1396 | 0.1494 | 0.1513 |
| Semantic + Skill + Lexical | 0.1044 | 0.1210 | 0.1336 | 0.1439 | 0.1457 |
| Without lexical | 0.0862 | 0.1050 | 0.1188 | 0.1299 | 0.1317 |
| Without semantic | 0.0695 | 0.0885 | 0.1020 | 0.1134 | 0.1154 |
| Without skill | 0.0798 | 0.1011 | 0.1148 | 0.1233 | 0.1255 |
| Without structured | 0.1035 | 0.1197 | 0.1320 | 0.1418 | 0.1442 |

| Model | MAP@5 | MAP@10 | MAP@20 | MAP@50 | MAP@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline char | 0.0222 | 0.0137 | 0.0084 | 0.0072 | 0.0092 |
| Baseline RRF | 0.0227 | 0.0139 | 0.0088 | 0.0080 | 0.0109 |
| Baseline skill | 0.0176 | 0.0111 | 0.0073 | 0.0074 | 0.0101 |
| Baseline TF-IDF | 0.0222 | 0.0142 | 0.0089 | 0.0082 | 0.0107 |
| Baseline word | 0.0224 | 0.0137 | 0.0086 | 0.0073 | 0.0097 |
| Full Hybrid | 0.0176 | 0.0123 | 0.0080 | 0.0075 | 0.0104 |
| Hybrid RRF | 0.0251 | 0.0156 | 0.0096 | 0.0086 | 0.0112 |
| Rrf skill semantic | 0.0228 | 0.0145 | 0.0094 | 0.0083 | 0.0112 |
| Rrf skill tfidf | 0.0227 | 0.0139 | 0.0088 | 0.0080 | 0.0109 |
| Rrf tfidf semantic | 0.0198 | 0.0131 | 0.0084 | 0.0077 | 0.0103 |
| Semantic E5 | 0.0210 | 0.0134 | 0.0082 | 0.0069 | 0.0094 |
| Semantic + Lexical | 0.0216 | 0.0139 | 0.0088 | 0.0080 | 0.0106 |
| Semantic MiniLM | 0.0189 | 0.0134 | 0.0087 | 0.0079 | 0.0102 |
| Semantic + Skill | 0.0238 | 0.0153 | 0.0096 | 0.0086 | 0.0114 |
| Semantic + Skill + Lexical | 0.0216 | 0.0141 | 0.0088 | 0.0082 | 0.0110 |
| Without lexical | 0.0185 | 0.0125 | 0.0081 | 0.0076 | 0.0107 |
| Without semantic | 0.0149 | 0.0109 | 0.0071 | 0.0070 | 0.0099 |
| Without skill | 0.0177 | 0.0126 | 0.0079 | 0.0072 | 0.0094 |
| Without structured | 0.0231 | 0.0141 | 0.0090 | 0.0082 | 0.0111 |

| Model | nDCG@5 | nDCG@10 | nDCG@20 | nDCG@50 | nDCG@100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline char | 0.0456 | 0.0408 | 0.0377 | 0.0464 | 0.0713 |
| Baseline RRF | 0.0459 | 0.0407 | 0.0395 | 0.0515 | 0.0831 |
| Baseline skill | 0.0368 | 0.0348 | 0.0354 | 0.0516 | 0.0822 |
| Baseline TF-IDF | 0.0440 | 0.0425 | 0.0404 | 0.0529 | 0.0817 |
| Baseline word | 0.0471 | 0.0413 | 0.0394 | 0.0472 | 0.0738 |
| Full Hybrid | 0.0369 | 0.0387 | 0.0369 | 0.0502 | 0.0814 |
| Hybrid RRF | 0.0496 | 0.0460 | 0.0418 | 0.0539 | 0.0819 |
| Rrf skill semantic | 0.0477 | 0.0429 | 0.0417 | 0.0525 | 0.0844 |
| Rrf skill tfidf | 0.0459 | 0.0407 | 0.0395 | 0.0515 | 0.0831 |
| Rrf tfidf semantic | 0.0430 | 0.0416 | 0.0400 | 0.0516 | 0.0792 |
| Semantic E5 | 0.0452 | 0.0431 | 0.0382 | 0.0454 | 0.0747 |
| Semantic + Lexical | 0.0457 | 0.0430 | 0.0409 | 0.0526 | 0.0817 |
| Semantic MiniLM | 0.0415 | 0.0434 | 0.0421 | 0.0522 | 0.0784 |
| Semantic + Skill | 0.0509 | 0.0461 | 0.0419 | 0.0532 | 0.0840 |
| Semantic + Skill + Lexical | 0.0452 | 0.0427 | 0.0392 | 0.0532 | 0.0822 |
| Without lexical | 0.0369 | 0.0374 | 0.0369 | 0.0504 | 0.0829 |
| Without semantic | 0.0318 | 0.0350 | 0.0341 | 0.0491 | 0.0801 |
| Without skill | 0.0381 | 0.0406 | 0.0383 | 0.0481 | 0.0737 |
| Without structured | 0.0482 | 0.0428 | 0.0399 | 0.0518 | 0.0842 |

## Paired bootstrap

2,000 resample, 24 kelompok deskripsi, dan 236 lowongan. Nilai adalah selisih proporsi atau skor MRR.

| Selisih | Recall@20 | CI 95% Recall | MRR@20 | CI 95% MRR |
| --- | ---: | --- | ---: | --- |
| e5 minus minilm | -0.0042 | [-0.0063, -0.0017] | +0.0026 | [-0.0173, 0.0218] |
| full hybrid minus rrf | -0.0007 | [-0.0044, 0.0027] | -0.0201 | [-0.0479, 0.0078] |
| full hybrid minus skill | +0.0008 | [-0.0029, 0.0046] | -0.0001 | [-0.0308, 0.0294] |
| full hybrid minus tfidf | -0.0013 | [-0.0066, 0.0041] | -0.0216 | [-0.0602, 0.0147] |
| full hybrid minus word | -0.0003 | [-0.0042, 0.0036] | -0.0222 | [-0.0527, 0.0132] |
| full minus without lexical | +0.0001 | [-0.0018, 0.0020] | -0.0031 | [-0.0208, 0.0113] |
| full minus without semantic | +0.0013 | [-0.0006, 0.0031] | +0.0137 | [0.0038, 0.0253] |
| full minus without skill | -0.0016 | [-0.0055, 0.0023] | +0.0009 | [-0.0253, 0.0252] |
| full minus without structured | -0.0010 | [-0.0042, 0.0021] | -0.0163 | [-0.0359, 0.0062] |
| hybrid rrf minus baseline rrf | +0.0007 | [-0.0016, 0.0030] | +0.0109 | [-0.0016, 0.0226] |
| hybrid rrf minus baseline word | +0.0011 | [-0.0019, 0.0045] | +0.0087 | [-0.0198, 0.0399] |
| selected semantic minus baseline tfidf | +0.0027 | [-0.0008, 0.0061] | -0.0087 | [-0.0336, 0.0159] |

| Model | CI 95% Recall@20 | CI 95% MRR@20 |
| --- | --- | --- |
| Baseline char | [0.0214, 0.0252] | [0.1037, 0.1564] |
| Baseline RRF | [0.0218, 0.0282] | [0.1073, 0.1646] |
| Baseline skill | [0.0205, 0.0260] | [0.0930, 0.1408] |
| Baseline TF-IDF | [0.0222, 0.0289] | [0.1066, 0.1714] |
| Baseline word | [0.0221, 0.0267] | [0.1148, 0.1634] |
| Full Hybrid | [0.0211, 0.0273] | [0.0945, 0.1393] |
| Hybrid RRF | [0.0227, 0.0284] | [0.1158, 0.1782] |
| Rrf skill semantic | [0.0228, 0.0303] | [0.1091, 0.1662] |
| Rrf skill tfidf | [0.0218, 0.0282] | [0.1073, 0.1646] |
| Rrf tfidf semantic | [0.0236, 0.0291] | [0.1036, 0.1475] |
| Semantic E5 | [0.0210, 0.0270] | [0.1092, 0.1565] |
| Semantic + Lexical | [0.0238, 0.0295] | [0.1080, 0.1551] |
| Semantic MiniLM | [0.0252, 0.0310] | [0.1097, 0.1476] |
| Semantic + Skill | [0.0221, 0.0311] | [0.1173, 0.1593] |
| Semantic + Skill + Lexical | [0.0215, 0.0278] | [0.1071, 0.1597] |
| Without lexical | [0.0211, 0.0269] | [0.0920, 0.1489] |
| Without semantic | [0.0198, 0.0259] | [0.0824, 0.1250] |
| Without skill | [0.0227, 0.0286] | [0.0951, 0.1357] |
| Without structured | [0.0219, 0.0290] | [0.1087, 0.1563] |

Resample memperlakukan kelompok utuh sebagai unit. Daya statistik terbatas dengan 24 kelompok test dan interval tanpa koreksi berganda.
Dua kontras tambahan terhadap TF-IDF dan word dihitung dari ranking test tersimpan setelah evaluasi beku sebagai analisis eksploratif.

## Profil CPU dan model lokal

| Encoder (revisi) | Dimensi | Model (MiB) | Embedding (MiB) | Muat (s) | CV (s) | Job (s) | Batch |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| e5 (`614241f622f5`) | 384 | 470.4 | 76.9 | 18.325 | 13.073 | 2.308 | 16 |
| minilm (`1110a243fdf4`) | 384 | 87.3 | 76.9 | 4.535 | 6.683 | 0.693 | 16 |

- e5 · 8=70.0 teks/detik, 16=80.7 teks/detik, 32=77.4 teks/detik. Teks unik CV 2961, job 343.
- minilm · 8=418.6 teks/detik, 16=426.9 teks/detik, 32=426.3 teks/detik. Teks unik CV 2961, job 343.

| Tahap sinyal hybrid | Waktu (s) | Peak RSS sampel (MiB) |
| --- | ---: | ---: |
| e5 | 0.273 | 551.9 |
| minilm | 0.300 | 562.2 |
| skill | 1.091 | 465.0 |
| structured | 0.318 | 531.8 |
| tfidf | 3.450 | 494.8 |
| word | 1.622 | 518.7 |

| Model | Waktu tahap evaluasi ranking (s) | Peak RSS sampel (MiB) |
| --- | ---: | ---: |
| Baseline char | 1.658 | 464.9 |
| Baseline RRF | 0.598 | 400.4 |
| Baseline skill | 0.098 | 302.1 |
| Baseline TF-IDF | 0.306 | 317.6 |
| Baseline word | 0.277 | 319.4 |
| Full Hybrid | 2.551 | 664.5 |
| Hybrid RRF | 1.685 | 697.6 |
| Rrf skill semantic | 0.533 | 697.8 |
| Rrf skill tfidf | 0.537 | 697.4 |
| Rrf tfidf semantic | 0.417 | 697.5 |
| Semantic E5 | 0.473 | 661.9 |
| Semantic + Lexical | 0.644 | 670.9 |
| Semantic MiniLM | 0.724 | 662.0 |
| Semantic + Skill | 0.349 | 670.8 |
| Semantic + Skill + Lexical | 0.276 | 698.1 |
| Without lexical | 0.211 | 696.5 |
| Without semantic | 0.204 | 697.3 |
| Without skill | 0.384 | 697.8 |
| Without structured | 0.694 | 697.8 |

Baseline mencakup query pada indeks yang telah disiapkan. Hybrid memakai matriks sinyal yang dihitung terpisah dan dipakai ulang pada grid. RSS adalah pengukuran satu proses, termasuk cache yang sudah berada di memori. Angka ini memisahkan biaya ranking dari pembentukan sinyal dan encoding, dengan kondisi pengukuran yang berbeda.

Batch similarity `24` lowongan. Penilaian memakai CPU dan file embedding riset float32 dengan pemetaan ID eksplisit.

## Verifikasi dan keterbatasan

Top-100 pada `J_000000` menghasilkan fingerprint `dbdbec0807b0de5564c7dee726f45c980b1c36028084fddb69eaa8ca9c94042c` sebelum dan sesudah reload.
Irisan kelompok lowongan {'all_three': 0, 'train__test': 0, 'train__validation': 0, 'validation__test': 0}. Irisan CV {'all_three': 2135, 'train__test': 4575, 'train__validation': 4858, 'validation__test': 2144}.

Benchmark mengukur pencarian pada deskripsi lowongan yang dipisahkan menurut hash teks pada pool CV bersama. Data sintetis berbahasa Inggris memakai pola berulang. Evaluasi penggunaan bahasa Indonesia, kandidat baru dan relevansi pada aplikasi nyata membutuhkan data serta penilaian tambahan.

## Grafik

- [recall_at_k](../models/hybrid_matching/visualizations/recall_at_k.png)
- [mrr_at_k](../models/hybrid_matching/visualizations/mrr_at_k.png)
- [semantic_distribution](../models/hybrid_matching/visualizations/semantic_distribution.png)
- [skill_distribution](../models/hybrid_matching/visualizations/skill_distribution.png)
- [hybrid_distribution](../models/hybrid_matching/visualizations/hybrid_distribution.png)
- [ablation](../models/hybrid_matching/visualizations/ablation.png)
- [runtime](../models/hybrid_matching/visualizations/runtime.png)
- [memory](../models/hybrid_matching/visualizations/memory.png)
