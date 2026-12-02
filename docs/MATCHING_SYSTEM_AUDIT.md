# Audit Baseline dan Hybrid Job Matching

Audit memakai konfigurasi dan artefak beku dari Prompt 14–15. Benchmark antar-metode tetap mengikuti pembagian train, validasi dan test per kelompok lowongan. Pemilihan konfigurasi memakai validasi. Pasangan tanpa label dinilai sesuai protokol peringkat historis dan tidak dipakai sebagai label negatif baru. Hasil historis tetap dicatat pada [baseline](BASELINE_EXPERIMENT_RESULTS.md) dan [hybrid](HYBRID_EXPERIMENT_RESULTS.md).

Uji pipeline memeriksa pemuatan manifest/revisi encoder lokal, dimensi embedding, normalisasi skill, pembobotan field, RRF dan tie-breaking yang deterministik. API memakai HybridService sebagai proses CPU dan mengembalikan komponen skor, gap dan kutipan. Tes membuktikan hanya CV yang dimiliki dan dipilih yang masuk analisis. Visibilitas item sekarang mengikuti filter snapshot yang sama dengan preview, PDF dan asisten.

Aksi **Tailor this CV** membawa masukan lowongan dan daftar skill dari hasil yang dipilih. CV Assistant memeriksa revisi terbaru dan menjalankan matching lokal lagi. Frasa lowongan dan skill yang hilang tidak menjadi bukti pengalaman pengguna. Generator matching ditutup ketika hasil diterima agar slot CPU segera bisa dipakai lagi. [Ukuran latensi dan waktu load](BACKEND_PERFORMANCE_AUDIT.md).
