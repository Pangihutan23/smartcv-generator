# SmartCV AI — Frontend dan UX

## Audit sebelum implementasi

- App Router mengarahkan root ke daftar CV. Repository dan CV memiliki layout, navigasi, serta bootstrap sesi masing-masing. Perpindahan antarhalaman dapat memicu refresh sesi tambahan.
- Sidebar repository berfungsi sebagai pemilih kategori. Halaman CV memiliki header berbeda dan tidak menyediakan halaman ringkasan, profil, atau pengaturan.
- Sistem visual memakai dua kumpulan warna, tombol, dan panel. Komponen shadcn Button sudah tersedia. Dialog native dan komponen status dapat dipakai bersama.
- Editor telah mendukung tiga panel, pergantian panel mobile, kontrol urutan, autosave dengan revisi, dan preview HTML bersama. Dialog ekspor dapat dipoles tanpa mengubah API PDF.
- Daftar CV menampilkan metadata dasar, dengan preview hanya dari editor. API profil dan sesi sudah mendukung layar akun. Form login belum memiliki kontrol visibilitas kata sandi.
- Halaman memiliki loading dan retry pada beberapa alur. Navigasi kehilangan fokus dan penanganan sesi kedaluwarsa perlu dibuat konsisten. Pengujian responsif perlu mencakup area PDF, form, dan sesi akun.

## Design system

| Token | Nilai |
| --- | --- |
| Aksi utama dan aktif | Indigo `#5140BD` dengan latar aktif `#EFECFF` |
| Latar dan surface | `#F7F7FB` dan putih `#FFFFFF` |
| Teks dan teks pendukung | `#201B34` dan `#57546A` |
| Batas dan fokus | `#DEDCE8` dan `#6A53D6` |
| Status | Hijau `#17654F`, amber `#865307`, merah `#A12340`, biru `#214C95` |
| Jarak | 4, 8, 12, 16, 24, dan 32 px |

Workspace memakai Segoe UI serta fallback font sistem. Heading, isi, metadata, dan label memakai ukuran relatif. Primary action memakai Button shadcn yang sudah tersedia. CSS workspace menyediakan gaya bersama untuk kontrol formulir, panel, tab, badge, dan tabel. Drawer dan dialog konfirmasi menggunakan dialog native. Menu akun dan tooltip sidebar memakai Radix.

## Layout dan rute

| Rute | Fungsi |
| --- | --- |
| `/dashboard` | Statistik dari API, CV terbaru, quick actions, dan panduan awal jika daftar CV kosong |
| `/dashboard/cvs` | Pencarian, filter status, preview, dan tindakan terhadap CV |
| `/dashboard/cvs/[cvId]/edit` | Editor section, item, template, preview, dan ekspor PDF |
| `/dashboard/repository` | Kelola 15 kategori dalam kelompok Profile, Experience, Portfolio, Credentials, Skills, dan Custom |
| `/dashboard/profile` | Edit nama tampilan, headline, locale, timezone, dan URL avatar. Email ditampilkan sebagai informasi akun. |
| `/dashboard/settings` | Ubah kata sandi, kelola sesi, dan nonaktifkan akun dengan konfirmasi |
| `/dashboard/help` | Panduan repository, CV, ekspor, dan akun |

Layout berbagi satu sesi dan satu QueryClient. Sidebar dapat diciutkan. Pada lebar hingga 860 px, navigasi pindah ke drawer. Editor menyesuaikan dengan lebar panel yang tersedia, termasuk saat sidebar terbuka pada tablet. Daftar CV berubah dari grid menjadi satu kolom pada layar kecil. Pengaturan memakai tabel sesi yang bisa dibaca pada layar sempit.

## Aksesibilitas dan feedback

- Skip link menuju isi halaman, status aktif melalui `aria-current`, serta tombol dan input dengan nama aksesibel.
- Fokus terlihat dan target sentuh diperbesar di layar kecil. Dialog mendukung Escape dan mengembalikan fokus ke kontrol pembuka. Kontrol naik/turun tetap tersedia untuk pengurutan.
- Feedback sukses dan gagal tersedia sebagai toast atau pesan inline. Loading menampilkan skeleton atau status yang dapat diumumkan pembaca layar. Form profil dan editor memperingatkan pengguna saat ada perubahan yang belum disimpan.
- Perubahan kata sandi, penghentian sesi sendiri, dan deaktivasi mengembalikan pengguna ke halaman login setelah API mengonfirmasi. Access token ada di memori dan refresh token tetap memakai cookie HttpOnly.

## Kinerja dan verifikasi

Sesi serta query profil, daftar CV, dan ringkasan repository digunakan bersama antarrute. Pencarian memakai nilai terdefer agar perenderan input dan tabel tetap responsif. Daftar CV merender sembilan kartu per halaman. Preview hanya diminta untuk revisi yang tampil. Layar profil dan pengaturan memakai segment App Router tersendiri.

Pengujian Edge lokal memakai akun sintetis dan PostgreSQL SmartCV AI dalam transaksi yang di-rollback. Skenario mencakup login, CRUD repository, pembuatan dan pengeditan CV, duplikasi, arsip dan pemulihan, profil, perubahan kata sandi, deaktivasi, serta unduhan PDF dari mobile. Pratinjau tetap menampilkan snapshot CV setelah entri sumber dihapus. Pengujian lebar 360, 390, 430, 768, 1024, 1280, 1440, dan 1920 px meliputi tujuh halaman utama. Pemeriksaan aksesibilitas mencakup fokus keyboard, penutupan dialog dengan Escape, pengembalian fokus, label formulir, dan rasio kontras teks utama.

## Tangkapan layar lokal

Tangkapan layar menggunakan data sintetis. Direktori `.cache/ui-verification/` diabaikan oleh Git.

| Halaman | Desktop | Mobile |
| --- | --- | --- |
| Dashboard | `dashboard-desktop.png` | `dashboard-mobile.png` |
| Repository | `repository-desktop.png` | `repository-mobile.png` |
| Daftar CV | `cv-dashboard-desktop.png` | |
| Editor CV | `cv-editor-desktop.png` | `cv-editor-mobile.png` |
| Profil | `profile.png` | |
| Pengaturan | `settings.png` | |
