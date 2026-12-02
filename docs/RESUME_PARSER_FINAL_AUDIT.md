# Audit akhir Resume Parser

Verifikasi memakai PDF dan DOCX sintetis. Corpus unit mencakup dokumen Indonesia dan Inggris, heading berulang, tabel, bullet, beberapa riwayat kerja, simbol C++ serta kasus tanggal yang memerlukan klarifikasi. PDF satu dan dua kolom diuji untuk keberadaan teks dan ketepatan referensi halaman. Kasus multi-halaman memastikan halaman kosong tidak digabung sebagai bukti. DOCX memakai referensi paragraf dan sel tabel.

Suite memeriksa signature, jenis berkas, batas ukuran, jumlah halaman, keamanan arsip/XML, timeout dan input rusak. PDF gambar tanpa lapisan teks menghasilkan status pemindaian tanpa OCR. Kolom rumit, tabel PDF dengan urutan baca yang ambigu, serta CV tanpa heading dapat menghasilkan klasifikasi yang memerlukan koreksi pengguna. Pemeriksaan dua kolom memverifikasi ekstraksi dan referensi, dengan kepastian urutan semantik tetap terbatas.

Uji API memverifikasi review, pemilihan entri, impor bertahap, duplikasi, dan kepemilikan. Uji Edge memakai PDF sintetis di desktop dan DOCX sintetis di ponsel. Kedua alur tetap memerlukan konfirmasi sebelum entri masuk ke repository. [Desain parser](RESUME_PARSING.md) dan [hasil Edge](END_TO_END_TEST_REPORT.md).
