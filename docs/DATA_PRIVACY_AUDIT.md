# Audit privasi dan kontrol pengguna

| Permukaan | Batas data dan tindakan |
| --- | --- |
| Data Repository | Entry dan pencarian memakai pemilik dari sesi. Pemilihan item untuk CV dilakukan oleh pengguna dan menghasilkan snapshot. |
| CV Builder | Preview dan PDF membaca revisi tersimpan dengan filter bagian dan item terlihat. Perubahan visibilitas menggunakan pemeriksaan revisi. |
| Resume Parser | Dokumen diproses sementara. Hasil terkait pengguna dan sesi. Isi yang akan disimpan ditinjau dan dipilih untuk impor. |
| Job Matching | Backend memuat CV yang dipilih dan dimiliki. Field, item dan bagian tersembunyi dikecualikan. Aksi Tailor this CV membawa satu lowongan di memori SPA. |
| CV Assistant | Target dimuat dari snapshot terpilih. Field kontak dan metadata pribadi dikecualikan atau direduksi saat dikenal. Pemotongan excerpt dilakukan setelah redaksi. |
| Gemini | Persetujuan boolean eksplisit diperlukan setiap permintaan eksternal. Input dibatasi. Prompt tidak memiliki kredensial, akses repository atau tool. |
| Persetujuan dan pemulihan | Draf dipisahkan dari CV. Persetujuan berlaku pada satu draf dan satu revisi. Riwayat teks sebelum dan sesudah menempel pada CV. Penghapusan dokumen menghapus riwayat melalui cascade. |

Nama dan kontak yang tersisip dalam bentuk tidak dikenali masih bisa tampil pada teks bebas yang dipilih. Redaksi pola mengurangi paparan dan bukan anonimisasi lengkap. Ketentuan data penyedia berbeda antara jenis layanan dan status kuota proyek tidak diverifikasi. Hanya fixture sintetis yang dipakai saat benchmark. [Ketentuan data Gemini](https://aistudio.google.com/docs/terms#data-use-unpaid).
