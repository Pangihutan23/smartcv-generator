# Aturan pengembangan SmartCV AI

## Lingkungan pengembangan

- Lakukan pengembangan secara lokal tanpa Docker.
- Gunakan Python 3.12, Node.js 22, dan PostgreSQL 17.

## Database dan dataset

- Gunakan database khusus SmartCV AI untuk pengembangan dan pengujian. Jangan mengubah database chatbot lama atau menjalankan migrasi dan seed terhadapnya.
- Pertahankan ketiga file Parquet asli di `D:\Projek CV`. Jangan menghapus, mengubah, atau memindahkan file tersebut. Lakukan pengolahan pada salinan kerja.
- Simpan kredensial di `.env` lokal dan dataset privat di lokasi yang diabaikan Git.

## Kendali pengguna atas CV

- Pengguna memiliki kontrol penuh atas konten CV mereka.
- AI boleh menyarankan perubahan. Perubahan hanya boleh diterapkan pada CV setelah pengguna secara eksplisit menyetujuinya.
