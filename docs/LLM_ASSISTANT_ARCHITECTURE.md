# Arsitektur Asisten CV SmartCV AI

Buka **CV Assistant** di dashboard dan pilih satu CV tersimpan. Asisten menyediakan ringkasan pendek, standar, dan terperinci dalam enam gaya. Pengguna dapat memperjelas deskripsi pekerjaan, magang, proyek, organisasi, kepanitiaan, kegiatan sukarela dan skill, mengoreksi tata bahasa, menerjemahkan Indonesia dan Inggris, meninjau tulisan untuk ATS, menyesuaikan deskripsi dengan lowongan, dan berdiskusi lewat chat.

## Penyedia yang digunakan

SmartCV memakai kembali Google Gemini `gemini-flash-lite-latest` melalui kredensial penyedia chatbot yang sudah ada. Chatbot memakai rute kompatibel OpenAI `/v1beta/openai/chat/completions`. Adapter SmartCV memakai API native Gemini `streamGenerateContent` untuk JSON terstruktur dan streaming. Kedua aplikasi memiliki klien dan kebijakan penanganan error masing-masing.

Atur `LLM_EXISTING_CONFIG_FILE` di `.env` SmartCV ke berkas dotenv chatbot yang berisi `LLM_API_BASE_URL`, `LLM_API_MODEL`, dan `LLM_API_KEY`. SmartCV membaca ketiga nilai dari file itu ketika konfigurasi LLM SmartCV lainnya kosong. Penyedia jarak jauh dibatasi ke host HTTPS `generativelanguage.googleapis.com`. Header autentikasi hanya berada di proses backend. Konfigurasi loopback kompatibel OpenAI yang memang sudah tersedia dapat memakai variabel `LLM_` SmartCV dan mengembalikan JSON biasa. Konfigurasi tersebut bersifat opsional.

Metadata Google yang diverifikasi pada 28 November 2026 melaporkan batas masukan 1.048.576 token dan keluaran 65.536 token. SmartCV memakai batas operasional yang lebih kecil yaitu 48 KB untuk permintaan generasi, 15.000 karakter untuk konteks CV yang dipilih, 8.000 karakter untuk deskripsi pekerjaan, dan 3.000 token keluaran. Adapter menerapkan timeout 35 detik per percobaan dengan batas koneksi lima detik. SmartCV membatasi enam permintaan per akun dan sesi setiap menit dan dua generasi simultan per proses. Kuota Google mengikuti proyek API chatbot dan dapat berubah. Periksa [API generate content](https://ai.google.dev/api/generate-content), [keluaran terstruktur](https://ai.google.dev/gemini-api/docs/structured-output), dan [kuota Gemini](https://ai.google.dev/gemini-api/docs/rate-limits).

## Konteks, privasi, dan validasi

1. FastAPI mengautentikasi sesi aktif, memeriksa kepemilikan CV dan mencocokkan revisi tersimpan. Prompt hanya memuat bidang profesional yang relevan dari item terlihat, fakta yang diketik pengguna dan instruksi tugas.
2. Untuk layanan eksternal, pengguna memberi persetujuan untuk setiap pengiriman, termasuk regenerasi dan pertanyaan lanjutan. Data kontak pada bagian personal dikecualikan. Pola email, URL, telepon, identitas tertentu, token, serta nilai pribadi yang diketahui direduksi dari teks bebas. Deteksi pola melewatkan format yang belum dikenali. Jenis kuota akun belum diverifikasi. Google melarang informasi sensitif, rahasia, dan personal pada kuota gratis. Gunakan materi sintetis atau anonim untuk kuota tersebut dan periksa teks bebas sebelum menyetujui. [Ketentuan Gemini API](https://aistudio.google.com/docs/terms#data-use-unpaid).
3. Untuk tinjauan ATS dan penyesuaian lowongan, Hybrid AI Job Matching menjalankan analisis lokal pada revisi yang sama. SmartCV meneruskan ringkasan skill yang cocok, belum terverifikasi, atau belum pasti. Tuliskan baris `Required skills:` atau padanan Indonesia untuk membantu deteksi terstruktur. Deskripsi pekerjaan, skor, instruksi pengguna dan chat tidak menjadi bukti keahlian kandidat.
4. Instruksi sistem dipisahkan dari data yang dikutip. Model tidak diberi alat, akses ke database, riwayat pengguna lain, atau API tindakan. Teks dokumen, lowongan dan chat diperlakukan sebagai data tidak tepercaya.
5. Klien menerima status saat paket nyata mulai datang dari provider. Server merakit JSON, memeriksa skema dan panjang, serta mencoba satu permintaan ulang terbatas jika respons tidak valid. Teks parsial tidak diteruskan ke antarmuka. Hasil bisa dibatalkan dari browser.
6. Usulan perlu menyertakan kutipan literal dari sumber yang dikirim. Server memeriksa ID, target, angka, istilah, nama, negasi, cakupan tanggung jawab, kosakata, serta indikator bahasa. Aturan konservatif bisa menahan terjemahan atau parafrasa yang sebenarnya valid. Server menampilkan kebutuhan klarifikasi. Rekomendasi bebas dari model merupakan masukan penulisan dan perlu ditinjau pengguna.

## Persetujuan dan pemulihan

Draf dan chat disimpan sementara di memori proses backend berdasarkan akun, sesi dan CV selama 20 menit sejak permintaan terakhir. Draf tidak membuat revisi database. Pengguna membandingkan, melihat bukti, menyalin, mengedit, menolak, atau menanyakan alternatif dan mengonfirmasi satu usulan pada satu waktu. Untuk mengisi ringkasan kosong, buat bagian Summary yang terlihat di CV Builder terlebih dahulu.

Persetujuan mengunci baris CV, memeriksa revisi dan teks target, lalu memakai penyimpanan CV Builder. Perubahan hanya menyentuh deskripsi yang disetujui. Riwayat mencatat sebelum dan sesudah pada transaksi yang sama. Migrasi `0005_cv_assistant` menambah tabel riwayat ke database SmartCV. Pemulihan memerlukan konfirmasi dan revisi sekarang. Konflik terjadi jika teks target sudah berubah. Riwayat juga meliputi ringkasan baru yang dapat dipulihkan menjadi bagian kosong. Penghapusan CV menghapus riwayatnya melalui relasi kepemilikan.

## API

Semua rute membutuhkan sesi aktif. Prefiksnya `/api/v1/ai/assistant`.

| Metode | Rute | Kegunaan |
| --- | --- | --- |
| GET | `/config` | Status konfigurasi, model, mode dan streaming |
| GET | `/cvs/{cv_id}` | Metadata dan target dari CV tersimpan |
| POST | `/generate` | Tugas penulisan dan chat. Kirim `cv_id`, `expected_revision`, `feature`, opsi, dan `consent: true` untuk provider eksternal |
| POST | `/cvs/{cv_id}/apply-suggestion` | Konfirmasi `suggestion_id`, `expected_revision`, `confirm: true`, dan opsional `edited_text` |
| DELETE | `/cvs/{cv_id}/suggestions/{suggestion_id}` | Buang satu draf |
| DELETE | `/cvs/{cv_id}/conversation` | Bersihkan chat dan draf sementara untuk sesi dan CV |
| GET | `/cvs/{cv_id}/history?limit=20&offset=0` | Baca perubahan yang disetujui oleh pemilik CV |
| POST | `/cvs/{cv_id}/history/{entry_id}/restore` | Konfirmasi pemulihan dengan `expected_revision` dan `confirm: true` |

Gunakan `Accept: application/x-ndjson` pada `/generate` untuk menerima `stage`, `result`, atau `error`. Respons JSON biasa tersedia. Keadaan konfigurasi berbeda dari ketersediaan sesaat. Timeout, kuota dan respons provider yang rusak dilaporkan tanpa isi mentah. CV yang berubah memerlukan generasi ulang. Riwayat adalah bagian dari CV tersimpan, sedangkan chat dan draf hilang saat backend dimulai ulang.

[Tinjauan mutu dan cara mengulang uji sintetis](LLM_QUALITY_EVALUATION.md).

## Integrasi dan pemeriksaan bukti setelah audit

Job Matching menyediakan **Tailor this CV** pada hasil masing-masing CV. Halaman asisten menerima input lowongan dan daftar skill dari pilihan tersebut dalam memori workspace. Pemrosesan eksternal tetap membutuhkan target yang terlihat serta persetujuan baru. Backend memakai CV tersimpan dengan revisi terbaru yang diminta dan menjalankan matching lokal kembali.

Server menyamarkan kontak sebelum memotong cuplikan. Pemeriksa bukti mengenali beberapa padanan frasa yang dikurasi dan membandingkan pasangan angka-satuan yang dikenal, atribusi eksplisit pihak lain, dan pergeseran peran teknologi. Pemeriksaan tersebut konservatif pada arti yang belum dapat dibuktikan. Draf yang tertahan menyediakan pertanyaan klarifikasi. [Audit privasi](DATA_PRIVACY_AUDIT.md).
