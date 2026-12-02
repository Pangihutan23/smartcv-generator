# Audit akhir aksesibilitas

Pada 2 Desember 2026, Playwright membuka Microsoft Edge pada build produksi lokal. Tes berjalan dengan akun sintetis dan API fixture pada transaksi rollback. Pengukuran kontras mengambil warna CSS yang dihitung Edge dan melapiskan latar solid dari elemen serta induknya. Ambang WCAG 2.2 AA yang dipakai adalah 4,5:1 untuk teks biasa, 3:1 untuk teks besar dan 3:1 untuk komponen visual yang diperlukan. WCAG mengecualikan kontrol nonaktif dari persyaratan kontras terkait. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

| Sampel aktual dari Edge | Rasio | Ambang diterapkan |
|---|---:|---:|
| Judul dashboard | 13,81:1 | 3:1 |
| Label field login | 16,56:1 | 4,5:1 |
| Tombol utama login | 7,45:1 | 4,5:1 |
| Tautan sidebar dan opsi menu akun | 8,27:1 | 4,5:1 |
| Teks sekunder dialog PDF dan status ekspor | 7,29:1 | 4,5:1 |
| Placeholder pencarian repository | 7,29:1 | 4,5:1 |
| Teks sekunder pada panel Resume Parser | 6,82:1 | 4,5:1 |
| Pesan validasi login | 7,42:1 | 4,5:1 |
| Teks sukses dan ikon sukses simpan profil | 16,56:1 dan 6,97:1 | 4,5:1 dan 3:1 |
| Badge sesi aktif pada Settings | 8,27:1 | 4,5:1 |
| Batas input login dan select PDF | 4,13:1 | 3:1 |
| Batas pencarian repository | 3,86:1 | 3:1 |
| Outline fokus keyboard pada select PDF | 5,50:1 | 3:1 |
| Outline ketika file diseret ke parser | 7,45:1 | 3:1 |
| Teks tombol ekstraksi nonaktif setelah komposit opasitas | 2,51:1 | Dikecualikan |

Warna batas lama `#dedce8` terhadap putih sekitar 1,36:1. Batas kontrol yang dibutuhkan untuk mengenali input, select, textarea, dan pencarian kini memakai `#817993`. Token batas kartu dekoratif terpisah. Placeholder memakai warna teks redup yang memenuhi ambang di sampel. Indikator tab, seret file, checkbox dan progress Resume Parser memakai warna aksen gelap. Outline fokus tab berada di dalam tombol.

## Keyboard dan struktur

- Dashboard, Repository, daftar CV, editor CV, profil, Settings, Resume Parser, Job Matching, dan CV Assistant dibuka. Pengujian login menilai label, error `role=alert`, dan deskripsi field di pohon aksesibilitas Edge.
- Pengujian dashboard menunggu sesi pulih, lalu menekan Tab dan Enter pada tautan lompat. Fokus mendarat di konten. Menu akun menerima Enter, End dan Escape serta mengembalikan fokus pemicu. Menu mobile dibuka dengan Space dan ditutup dengan Escape.
- Dialog ekspor PDF memiliki nama, deskripsi, label opsi dan status live. Pengujian menelusuri Tab dan Shift+Tab, memeriksa bahwa fokus tidak masuk ke elemen halaman di belakang dialog, lalu memeriksa pengembalian fokus setelah Escape.
- Resume Parser serta Job Matching kini memiliki landmark `main`. Setelah mengunggah PDF atau DOCX, pengujian menemukan satu tab terpilih, memindah fokus dengan panah, Home dan End, serta memeriksa referensi tab ke panel hasil.
- Inspeksi semantik mencakup satu landmark utama, judul level 1 pada halaman teruji, tabel sesi dengan header kolom dan baris, nama tombol ikon, atribut expandable, dan status ekspor. Status pemuatan parser dan sesi tersedia melalui elemen progress/region status pada inspeksi kode.

## Tampilan responsif dan batas cakupan

Tujuh route menguji overflow level dokumen pada 360, 390, 430, 768, 1024, 1280, 1440 dan 1920 px. CV Assistant juga diperiksa pada 320 px dan dengan ukuran font akar 200% secara terpisah. Di 390 px, target tombol navigasi memenuhi ukuran minimum 24 × 24 CSS px dan fokus kembali setelah dialog ditutup. Uji parser, matching, dan asisten mencakup desktop dan mobile.

Pengujian semantik memakai snapshot ARIA Edge dan inspeksi kode. Sesi ini tidak punya jalur audio untuk memverifikasi hasil pembacaan Narrator atau NVDA. Pengubahan ukuran font akar mensimulasikan pembesaran teks, dengan browser zoom dan forced colors tersisa untuk verifikasi manual. Sampel warna solid tidak mencakup semua state, latar gradien, atau frame animasi indikator loading. Hasil menunjukkan temuan yang diperbaiki dan cakupan uji, tanpa sertifikasi kepatuhan WCAG menyeluruh.
