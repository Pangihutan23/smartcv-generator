# Pemeriksaan akhir keamanan dan privasi

| Area | Bukti Prompt 18 | Batas cakupan |
|---|---|---|
| Autentikasi dan sesi | Tes Argon2id, login gagal generik, refresh berotasi, penolakan replay, revokasi, ganti password, deaktivasi dan logout | Pengiriman reset password publik belum diimplementasikan. Perimeter trafik publik belum diuji |
| Otorisasi dan kepemilikan | Tes akun sintetis terpisah untuk repository, CV, PDF, parser, matching, asisten, dan histori. Query memakai parameter dan relasi CV memiliki FK gabungan | Otorisasi baris berada pada layanan. Role database aplikasi pemilik skema dan RLS belum diterapkan |
| Cookie, CORS, origin | Tes HttpOnly, SameSite, pembatasan path, konfigurasi Secure, origin refresh/logout dan CORS. Endpoint CV aktual menolak akses tanpa sesi | Startup diuji dengan HTTP loopback. Terminasi TLS dan reverse proxy publik di luar cakupan |
| File dan HTML | Tes jenis dan ukuran upload, arsip terbatas, batas halaman, validasi content-type, sanitasi teks dan rendering PDF dengan template | Pengujian memakai fixture dan validasi defensif |
| AI, consent dan redaksi | Tes consent sebelum panggilan, penghapusan bidang kontak dari payload, ID internal, token dan email sintetis, pembatasan bukti, log fixture tanpa teks CV, serta respons tidak tepercaya | Pola redaksi otomatis bergantung pada format yang dikenal. Isi yang disetujui pengguna untuk pengiriman tetap tunduk pada kebijakan provider |
| Rate limit dan quota | Batas aplikasi, konkurensi, cooldown provider dari `Retry-After`, respons dengan pesan aman. Fixture memastikan permintaan ganda tertahan | Cooldown tersimpan per proses. Proteksi deployment multi-instance belum diuji |
| Kendali pengguna | Seleksi repository dan penerapan saran melalui tindakan pengguna. Penolakan, konfirmasi, pengecekan revision, kepemilikan dan pemulihan diuji | Tindakan tanpa persetujuan ditolak oleh API |

Pemindaian mencari kemunculan kredensial lokal semasa audit dan pola umum kunci Gemini pada source yang dilacak dan belum dilacak, bundle frontend, serta log aktif. Pemeriksaan tersebut selesai dengan nol kecocokan. Path `.env` privat tidak muncul pada indeks Git atau riwayat. Hasil berlaku pada workspace dan pola yang diuji.

Audit live memakai CV sintetis. Pengujian browser menggunakan fixture provider pada alur asisten, sehingga isi CV akun pengguna lokal tidak masuk pengujian. Log hanya dicatat sebagai kategori error dan jejak operasional yang diperlukan. [Keamanan historis](SECURITY_AUDIT.md) · [Privasi historis](DATA_PRIVACY_AUDIT.md) · [Audit dependency](DEPENDENCY_SECURITY_FINAL_REPORT.md)
