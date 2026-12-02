# Audit akhir CV Builder dan PDF

Filter yang sama memilih bagian serta item terlihat untuk preview HTML, PDF, matching dan CV Assistant. Pengubahan visibilitas item memakai revisi CV. Edit tampilan mempertahankan status item tersembunyi. Editor menjelaskan cara menambahkan bagian Personal details ketika data personal sudah disimpan.

Matriks PDF menjalankan lima template dan dua kombinasi bahasa/ukuran per template. Sepuluh hasil diverifikasi sebagai PDF satu halaman dengan ukuran A4 atau Letter, teks yang dapat dipilih dan diekstrak, Unicode, bullet/separator, simbol C++, tautan HTTPS yang benar dan blok teks dalam batas halaman. Tes lama meliputi dokumen multi-halaman, penomoran, header/footer, margin dan snapshot terbaru. API menolak revisi basi. Sandbox iframe, escape HTML dan sanitizer tautan menjaga renderer pada data CV yang dipilih.

| Template | Kombinasi |
| --- | --- |
| Modern Professional | EN A4, ID Letter |
| Minimalist ATS | ID A4, EN Letter |
| Classic Professional | ID A4, EN Letter |
| Academic | EN A4, ID Letter |
| Creative Modern | ID A4, EN Letter |

Geometri blok teks menjadi pemeriksaan otomatis. Audit visual seluruh kemungkinan panjang dokumen dan kombinasi section belum tercakup. [Performa rendering](BACKEND_PERFORMANCE_AUDIT.md).
