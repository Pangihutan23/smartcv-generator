# Stabilitas fitur SmartCV AI

Pengujian memakai PostgreSQL SmartCV yang sudah dimigrasikan. Pengujian API dan browser menggunakan akun, CV, dan lowongan sintetis. Transaksi fixture di-rollback setelah tes. Bukti API dan Edge melengkapi pengujian unit dan ML.

| Modul | Bukti yang diperiksa |
|---|---|
| Autentikasi | Register dan login, hash Argon2id, refresh dan rotasi, logout, revokasi sesi, pembaruan password, dan blokir akun nonaktif |
| Personal Data Repository | CRUD terparametrisasi pada 15 kategori, query pencarian/filter/sort/paginasi, kepemilikan data, relasi skill dan rollback input bermasalah |
| Resume Parser | PDF dan DOCX di Edge, pengenalan keterampilan dan bukti, koreksi, penolakan dan impor selektif. Fixture Python mencakup bagian CV ID/EN, ekstraksi multi-bagian dan fallback lokal saat adapter eksternal gagal |
| CV Builder | Buat dan baca kembali 10 jenis CV, ID dan EN, lima template, seleksi manual, urutan dan visibilitas section, autosave, konflik revisi, serta snapshot yang konsisten terhadap perubahan repository |
| PDF | Matriks 10 kombinasi lima template dan dua bahasa, A4 dan Letter, teks Unicode dan selectable, tautan, render panjang dan pagination. Edge mengunduh A4 serta Letter dan mengecek dimensi dan teks |
| Baseline Matching | Tes unit dan data riil fixture memeriksa artefak baseline, pemeringkatan dan hasil benchmark beku melalui suite ML |
| Hybrid Matching | CV tunggal dan perbandingan CV, ranking, skill gap, bukti, penyaringan section/item tersembunyi, dan pembacaan snapshot |
| CV Assistant | Ringkasan, project, pengalaman, organisasi, grammar, terjemahan, ATS, tailoring berbasis bukti, persetujuan, penolakan, konflik revisi dan rollback konten dari histori. Browser memakai provider fixture. Gemini live memakai skenario sintetis terpisah |
| Dashboard | Login dan logout di Edge, akses route utama, pengubahan nama profil sintetis, menu akun, akses daftar dan editor CV, serta menu mobile |

## Startup lokal

Cluster SmartCV 5433 dimulai melalui `pg_ctl`. FastAPI bind ke 127.0.0.1:8000 dan Next.js produksi ke 127.0.0.1:3000. Endpoint `/health/ready`, `/api/v1/health/vector` dan halaman `/dashboard` masing-masing memberi HTTP 200. Endpoint CV tanpa sesi memberi HTTP 401. Edge kemudian memakai frontend tersebut dan mengarahkan API ke fixture rollback pada skema yang sama. Dengan demikian, alur akun sintetis dan startup proses aktual punya bukti terpisah.

Sesudah Edge final lulus 7/7, proses Next.js dan FastAPI yang dimulai audit dihentikan berdasarkan PID. PostgreSQL berhenti melalui `pg_ctl -m smart`. Pemeriksaan ulang memastikan port 5433, 8000 dan 3000 bebas.

Editor menampilkan nama pada live preview setelah bagian Personal details dipasang dan data disertakan. PDF Edge memverifikasi teks dari snapshot yang sama. Tes produksi memeriksa render editor dinamis. Dev overlay Next.js Instant Navigation berada di luar cakupan tes produksi ini.

[Regresi dan ukuran performa](PROMPT_18_REGRESSION_REPORT.md) · [Aksesibilitas](ACCESSIBILITY_FINAL_AUDIT.md) · [Skenario Gemini](GEMINI_FINAL_VERIFICATION.md)
