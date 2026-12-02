# Audit akhir codebase SmartCV AI

Audit lokal 28 November 2026 dimulai dari main `f7d9276`. Cakupan mencakup router, model dan migrasi, layanan sesi dan repositori, snapshot CV, render, parser, matching, adapter Gemini, UI dan pengujian. Temuan di bawah dapat ditelusuri ke sumber dan skenario sintetis.

| ID | Modul | Tingkat | Bukti | Tindakan dan status |
| --- | --- | --- | --- | --- |
| CV-01 | CV Builder dan detail snapshot | Medium | API lama hanya punya visibilitas tingkat bagian dan field. Editor tidak menyediakan visibilitas item lengkap. | Tambah kontrol item yang memakai revisi dan otorisasi yang ada. Filter di detail snapshot bersama untuk preview, PDF, matching dan asisten. Ringkasan tetap memakai visibilitas bagian karena berisi satu item. |
| CV-02 | UX editor | Low | Saat data personal tersimpan tanpa bagian Personal details, preview kosong. Pengujian editor menguji kedua keadaan. | Tambah petunjuk di panel Structure. Bagian personal tetap ditambahkan melalui pilihan pengguna. |
| UI-01 | Navigasi Next.js | Low | Layout CV hanya mengembalikan `children`, sesuai segmen yang dilewati pada laporan Instant Insights. | Layout kini merender pembungkus yang transparan terhadap tata letak. Metadata ditetapkan di masing-masing halaman. Validasi Next.js tetap aktif. |
| AI-01 | Matching dan Assistant | Medium | Hasil matching berada di state halaman. Assistant hanya menerima lowongan yang dimasukkan kembali secara manual. | Tambah aksi Tailor this CV. Data pekerjaan yang dipilih diteruskan di cache sesi. Backend mengevaluasi ulang dengan revisi CV yang dimiliki dan persetujuan generasi terpisah. |
| AI-02 | Validator bukti | Medium | Korpus menguji sinonim yang dulu tertahan, jumlah yang dipindah ke objek berbeda, atribusi aksi pihak lain, dan perubahan alat uji menjadi atribut produk. | Tambah normalisasi frasa terbatas dan cek pasangan angka-satuan, atribusi dan perubahan peran teknologi. |
| AI-03 | Minimisasi data | Medium | Pemotongan sumber sebelum redaksi dapat membelah pola kontak sehingga fragmen tidak lagi dikenali. | Redaksi mendahului pemotongan kutipan. Tes memakai alamat sintetis pada batas potongan. |
| REL-01 | Matching | Low | Jalur sinkron mengambil hasil dari generator sebelum iterasi habis. | `resolve` menutup generator secara deterministik sehingga pengunci slot dilepas segera pada kedua pemanggil. |
| DEP-01 | Toolchain npm | Medium | Audit dependensi lengkap menelusuri entri moderat ke minimatch pada pohon development. Audit dengan `--omit=dev` tidak menemukan advisori. | Catat risiko toolchain dan evaluasi upgrade terarah. Lihat audit keamanan. |
| DB-01 | Isolasi tabel | Informational | Katalog PostgreSQL tidak menunjukkan RLS. Access control memakai sesi, predikat kepemilikan dan foreign key komposit untuk beberapa relasi. | Dokumentasikan model keamanan aktual. |
| ARCH-01 | LLM dan parser | Informational | Adapter ekstraksi opsional parser menggunakan kontrak ekstraksi, sedangkan CV Assistant menggunakan kontrak draf dan streaming Gemini. | Pertahankan perbedaan kontrak, batas dan consent. Validasi ukuran body terbatas pada jalur yang menerimanya. |

Dokumen kerja dan hasil terukur diindeks pada [status akhir](SMARTCV_AI_FINAL_STATUS.md).
