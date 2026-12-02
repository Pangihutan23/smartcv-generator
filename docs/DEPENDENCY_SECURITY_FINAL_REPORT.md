# Pemeriksaan akhir keamanan dependency

Pada 2 Desember 2026, `npm audit` awal melaporkan 10 entri moderate dan 1 critical. Versi JSON juga mencatat satu entri moderate turunan untuk `eslint-config-next`. Ketiga advisori langsung berasal dari dua paket transitif tooling. `npm audit --omit=dev --json` awal melaporkan 0.

| Paket | Advisori | Versi awal | Versi akhir | Status |
|---|---|---|---|---|
| `minimatch` | [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) | 9.0.9 dan 10.2.6 | 11.0.10 | Diperbaiki. Rentang terdampak ≥7 dan <11.0.1 |
| `minimatch` | [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) | 9.0.9 dan 10.2.6 | 11.0.10 | Diperbaiki. Rentang terdampak ≥7.4 dan ≤11.0.7 |
| `cross-spawn` | [GHSA-ghv9-86vm-4v8m](https://github.com/advisories/GHSA-ghv9-86vm-4v8m) | 7.0.6 | 7.1.0 | Diperbaiki. Rentang terdampak ≥7 dan <7.1.0 pada Windows |

- `shadcn → ts-morph → @ts-morph/common → minimatch` memakai shadcn 4.23.1, ts-morph 28.0.0 dan @ts-morph/common 0.29.1. Rantai tersebut menerima minimatch 11.0.10 melalui rentang normal.
- `eslint-config-next 16.3.7 → typescript-eslint 8.55.0 → @typescript-eslint/typescript-estree 8.55.0 → minimatch` memakai override 11.0.10 pada typescript-estree saja. Jalur impor fungsi `minimatch` tetap tersedia. Cabang ESLint lama dengan 3.1.5 berada di luar rentang advisori tersebut.
- `eslint 9.39.5 → cross-spawn` memakai override 7.1.0. Versi yang sama terdeduplikasi pada tooling yang memanggilnya melalui execa.

Versi TypeScript ESLint 8.74.0 sempat menghasilkan peringatan engine untuk `eslint-visitor-keys 5.0.1`, yang meminta Node 22.13.0 atau lebih baru pada seri 22. Versi akhir mempertahankan TypeScript ESLint 8.55.0 dan `eslint-visitor-keys 4.2.1`. Instalasi lockfile dengan `--engine-strict` lulus pada Node 22.12.0 dan npm 10.9.0. `npm ls --depth=0` selesai dan menunjukkan dua paket opsional Sharp/WASM berstatus extraneous yang juga terlihat sejak audit awal. Paket produksi utama tetap pada Next.js 16.4.6 dan React 19.3.1.

Audit akhir `npm audit`, `npm audit --json` dan `npm audit --omit=dev --json` masing-masing melaporkan 0 temuan pada registry saat pemeriksaan. Override perlu ditinjau ketika TypeScript ESLint pada lingkungan Node yang dipakai dapat menerima versi aman secara langsung. Hasil verifikasi tooling tercatat pada [regresi Prompt 18](PROMPT_18_REGRESSION_REPORT.md).

Diff versi akhir terbatas pada 13 lokasi lockfile dalam rantai tooling terkait, termasuk penambahan, penghapusan, dan perubahan versi. Versi paket Babel, ip-address, dan systeminformation yang sempat bergeser selama resolusi npm dipertahankan pada nilai awal.
