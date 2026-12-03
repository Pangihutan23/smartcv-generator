# Galeri dan pengaturan desain CV

SmartCV menyediakan 13 template versi 1. Galeri menampilkan thumbnail dokumen yang dirender dan membuka contoh sintetis. Setelah template diterapkan, editor memuat snapshot CV milik pengguna. Pengguna tetap memilih isi, visibilitas, urutan dan penempatan bagian.

## Lima template sebelumnya

Modern Professional (`modern-professional`), Minimalist ATS (`minimalist-ats`), Classic Professional (`classic-professional`), Academic (`academic`) dan Creative Modern (`creative-modern`) mempertahankan ID, versi, struktur dan warna default. Penyesuaian warna yang relevan tersedia melalui **Design settings**. Template lama memakai markup legacy.

## Delapan template baru

Gambar pembanding ditangkap dari HTML Jinja2 di Edge pada kanvas A4 794 × 1123 px dengan data fiktif. Perbandingan berfokus pada halaman CV di setiap referensi. Render menggunakan margin cetak, font lokal dan potret netral. Kepadatan akhir mengikuti isi yang disertakan pengguna.

| Template | Referensi | Ciri yang diperiksa | Hasil render |
|---|---|---|---|
| Classic Dark Sidebar | `140531.png` | Sidebar teal, potret besar di kiri, identitas di kanan, judul berbentuk pil dan rel sempit di tepi | [Lihat](assets/cv-templates/classic-dark-sidebar.webp) |
| Corporate Navy Header | `140448.png` | Pita navy, potret di batas header, kontak horizontal, profil selebar halaman dan dua kolom | [Lihat](assets/cv-templates/corporate-navy-header.webp) |
| Modern Teal Geometric | `140430.png` | Header arang dengan bidang diagonal teal, potret berbingkai bulat-sudut, kolom pendidikan dan indikator tingkat | [Lihat](assets/cv-templates/modern-teal-geometric.webp) |
| Minimalist Two-Column | `140321.png` | Garis tipis, nama kiri, potret bulat kanan, pemisah tegak dan judul berbutir | [Lihat](assets/cv-templates/minimalist-two-column.webp) |
| Warm Timeline Cards | `140251.png` | Header cokelat hangat, potret tumpang-tindih, kartu bersudut lembut dan garis berpenanda | [Lihat](assets/cv-templates/warm-timeline-cards.webp) |
| Charcoal Yellow Sidebar | `140222.png` | Sidebar arang, potret bulat, label emas, sudut diagonal dan judul bergaris | [Lihat](assets/cv-templates/charcoal-yellow-sidebar.webp) |
| Professional Blue Header | `140145.png` | Pita biru, nama kiri, potret tengah, kontak kanan, pemisah biru dan pola halus | [Lihat](assets/cv-templates/professional-blue-header.webp) |
| Premium Yellow Timeline | `CV-Template-01.jpg` | Bingkai potret D, sidebar arang dengan segitiga emas, pita identitas, garis timeline di kedua area dan indikator skill horizontal | [Lihat](assets/cv-templates/premium-yellow-timeline.webp) |

## Memilih dan mengubah desain

1. Buka **My CVs → Create CV** atau **Change template**. Kartu menampilkan kategori, susunan kolom, skema warna dan thumbnail. Pakai **Preview** untuk menelusuri desain, memilih A4 atau Letter, mengatur zoom dan memakai **Full page**. Di editor, **Apply template** menyimpan pilihan setelah ditinjau.
2. Buka **Design settings** untuk warna. Sembilan palet siap pakai dapat disunting sebagai **Custom**. Masukkan HEX, `rgb(r, g, b)`, atau tiga angka RGB. **Reset colors** menggunakan default template dan **Restore previous colors** mengambil set warna terakhir yang diganti. **Save design** menyimpan perubahan ke CV tersebut.
3. Pada template baru, buka **Profile photo** untuk mengunggah, mengganti, atau menghapus JPEG, PNG, atau WebP. Atur crop horizontal/vertikal dan zoom sambil melihat dokumen. Foto tampil saat bagian Personal details disertakan dan terlihat. Bentuk bingkai mengikuti template. Area foto kosong memakai placeholder netral.
4. Pilih bagian di panel **Content**, lalu pilih **Section placement**. Tersedia kombinasi header, footer, kolom kiri, kolom kanan, sidebar dan area utama sesuai template. **Template default** mengembalikan penempatan bawaan. Bagian tanpa aturan masuk ke area utama. Jika suatu area tidak tersedia setelah mengganti template, renderer memakai aturan default. Urutan drag-and-drop tetap berlaku di dalam masing-masing area.

## Warna, foto dan penyimpanan

Registry menyajikan desain, token warna dan palet. UI membatasi opsi pada token yang relevan. Nilai disimpan sebagai HEX enam digit. Jinja2 meneruskan token tersebut ke CSS custom properties. Pada permukaan berwarna yang membutuhkan teks invers, renderer memilih hitam atau putih untuk peran itu. Panel memperingatkan pasangan teks yang diuji jika rasio berada di bawah 4,5:1. Warna yang dipilih pengguna tetap berlaku. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

UI menerima foto sumber hingga 12 MB dan menyiapkan salinan JPEG hingga 768 px. API memvalidasi serta mengenkode ulang JPEG dengan Pillow 13.0.0 untuk membuang metadata sumber. Data URL dibatasi 450.000 karakter. Render mengizinkan gambar data melalui CSP, dan browser PDF tetap offline. Foto disimpan per CV dan tidak disertakan dalam daftar CV atau konteks Gemini.

Revisi Alembic `0006_cv_design_settings` menambahkan JSONB `cvs.design_settings` dengan default `{}`. Penempatan memakai `cv_sections.settings` yang sudah ada. Duplikasi menyalin pengaturan ke CV baru. Mutasi mengikuti lock parent, revision dan kepemilikan yang sama dengan editor. Downgrade menghapus kolom desain. Simpan backup bila harus mempertahankan pengaturan sebelum downgrade.

## Rendering dan API

Pembuatan dokumen memakai snapshot, visibilitas dan urutan bagian. `document.html` merender markup legacy atau menyertakan `gallery.html`. `document.css` memuat aturan bersama dan `gallery.css` memuat gaya template baru. Thumbnail, pratinjau galeri, pratinjau CV, dan PDF menggunakan `render_html`. Draft hanya memengaruhi satu respons HTML. Chromium mencetak HTML yang sama menjadi PDF dengan teks dan tautan.

| Endpoint | Tambahan |
|---|---|
| `GET /api/v1/cv-templates` | Metadata desain, 13 definisi dan sembilan palet |
| `GET /api/v1/cv-templates/{key}/{version}/sample?paper=A4` | HTML sintetis untuk template yang diminta |
| `PATCH /api/v1/cvs/{id}` | `design_settings.colors` dan `design_settings.photo` dengan `expected_revision` |
| `GET /api/v1/cvs/{id}/render/html` | HTML snapshot tersimpan dengan opsi `page_size` |
| `POST /api/v1/cvs/{id}/render/html` | HTML draft dengan `design`, `page_size` dan revision |
| `PATCH /api/v1/cvs/{id}/sections/{sectionId}` | `placement` atau `default` untuk menghapus override |

## Menambahkan template

1. Tambah ID slug dan versi di `apps/api/app/core/cv_templates.py`. Tentukan default warna, proporsi, bentuk potret, area yang tersedia, area fallback dan peta kategori bagian. Pertahankan ID dan versi yang telah disimpan oleh CV lama.
2. Tambahkan aturan yang terikat pada ID di `apps/api/app/rendering/templates/gallery.css`. Gunakan token `--paper`, `--header-fill`, `--side-fill`, `--accent`, `--ink`, `--muted`, `--heading-color`, dan `--rule`. Struktur area tersedia di `gallery.html`.
3. Untuk menambah palet, isi token di `PALETTES`. UI membaca pilihan dari katalog.
4. Render ulang WebP dari root. Thumbnail versi tetap tersimpan di `apps/web/public/cv-templates`. Opsi `--evidence` menyimpan tampilan A4 ukuran penuh.

```powershell
Set-Location 'D:\Projek CV\smartcv-ai'
& './apps/api/.venv/Scripts/python.exe' -m scripts.render_cv_gallery --evidence docs/assets/cv-templates
Set-Location 'apps/api'
& './.venv/Scripts/python.exe' -m pytest tests/integration/test_cv_design.py
```

Periksa hasil Edge dan PDF A4/Letter. Uji teks panjang, tautan, Unicode, konten tersembunyi, crop foto dan posisi area. Jalankan suite browser dari folder API dengan `SMARTCV_RESUME_BROWSER_URL=http://localhost:3000` saat frontend berjalan.

## Hasil pengujian

Audit lokal 3 Desember 2026 meluluskan 213 tes backend, 30 tes ML, dan 26 tes Vitest. Ruff, compileall, ESLint, TypeScript, serta build produksi selesai. Uji PDF pendek meliputi seluruh 13 template. Matriks 16 render baru menguji setiap template pada A4 dengan foto serta Letter dengan margin khusus tanpa foto. Pengujian memeriksa Unicode, tautan, pendidikan, keterampilan, dan pengalaman yang berlanjut ke halaman berikutnya. Delapan uji PDF per template mengonfirmasi bagian dan item tersembunyi tidak muncul. Delapan sampel pendek tambahan masing-masing menghasilkan satu halaman dengan warna kertas dan foto yang terdeteksi dalam PDF.

Sembilan tes Edge lulus, termasuk dua alur galeri dan pengaturan desain pada 1440 px dan 390 px. Posisi kartu pada 768 px mengonfirmasi dua kolom. Tes membuka pratinjau dengan keyboard dan memeriksa pemilihan template, zoom, full page, peringatan kontras, crop foto berlabel, penyimpanan, muat ulang dan unduhan PDF Letter. Akun sintetis dan perubahan CV browser berada dalam transaksi rollback.

Galeri memuat 13 WebP secara lazy, dengan ukuran gabungan 183.540 byte saat verifikasi. Sampel besar dimuat hanya ketika pengguna membuka pratinjau dan respons sintetis disimpan dalam cache terbatas. Perubahan warna dan crop memiliki jeda 225 ms sebelum permintaan HTML draft. Satu foto tersimpan bersama CV dan ukuran daftar CV tidak bertambah karena foto itu dikeluarkan dari respons daftar.

## Batasan

- Gambar pembanding memakai placeholder. Foto pengguna mengikuti bentuk dan crop yang terlihat pada draft.
- Zoom pratinjau adalah skala tampilan. Margin khusus pada dialog ekspor diterapkan oleh Chromium saat mencetak. Halaman lanjutan mengikuti panjang konten aktual.
- Restore mengambil satu set warna sebelumnya. Foto dan isi CV memiliki kontrol yang terpisah.
- Pemeriksaan aksesibilitas memakai Edge serta semantik keyboard. Pembacaan audio screen reader berada di luar cakupan.
