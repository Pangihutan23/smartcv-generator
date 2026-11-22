# Autentikasi dan pengelolaan pengguna SmartCV AI

FastAPI menyediakan registrasi, sesi, dan pengelolaan profil melalui `/api/v1`. Layanan mengelola transaksi, repository memakai kueri SQLAlchemy terparameterisasi, dan dependency Bearer memeriksa tanda tangan JWT serta sesi akun pada setiap akses yang dilindungi.

## Skema dan migrasi

| Tabel | Penyimpanan dan constraint |
|---|---|
| `users` | UUID, email yang dinormalisasi dan unik, hash Argon2id, nama lengkap, status aktif, waktu verifikasi email dan login, serta timestamp |
| `user_profiles` | UUID dan FK `user_id` unik. Memuat display name, headline, URL avatar, locale, zona waktu, dan timestamp |
| `auth_sessions` | UUID, FK ke akun, hash SHA-256 refresh token unik, waktu kedaluwarsa, pencabutan dan penggunaan, penanda rotasi, dan user-agent opsional. Ada indeks pemilik dan kedaluwarsa |
| `password_reset_tokens` | UUID, FK ke akun, hash unik, waktu kedaluwarsa dan penggunaan satu kali. Ada indeks pemilik dan kedaluwarsa |

Revisi `0001_auth_tables` membuat ketiga tabel akun, profil, dan sesi. Revisi `0002_password_reset` menambahkan penyimpanan internal untuk reset password. Tipe UUID PostgreSQL, foreign key, indeks, dan constraint diverifikasi pada `smartcv_ai` di `127.0.0.1:5433`.

## Password dan access token

- Password memiliki panjang 10–128 karakter. `pwdlib` menangani hashing dan verifikasi Argon2id. Sistem melakukan verifikasi terhadap hash dummy untuk email yang tidak terdaftar. Respons login sama untuk email tidak ditemukan, password salah, atau akun nonaktif.
- Access token memakai HS256 dengan kunci khusus dari `JWT_SECRET_KEY` di `.env` lokal atau `SMARTCV_JWT_SECRET_KEY` dari environment proses. Kunci minimal 32 byte. Setup lokal membuat kunci dengan generator acak kriptografis. [Konfigurasi lokal](../.env.example)
- JWT berlaku 15 menit dengan issuer `smartcv-ai`, audience `smartcv-ai-api`, UUID pengguna dan sesi, `jti`, `iat`, `exp` dan tipe `access`. Backend memvalidasi klaim dan memastikan sesi masih aktif serta masih dimiliki akun aktif sebelum melayani data pengguna. [Dokumentasi PyJWT](https://pyjwt.readthedocs.io/en/stable/api.html)

## Refresh token, cookie, dan Origin

Refresh token opaque dibuat dari 48 byte acak. Database menyimpan SHA-256. Sesi berakhir 30 hari setelah login awal. Rotasi mempertahankan waktu kedaluwarsa tersebut.

Login, rotasi, logout dan perubahan kredensial mengunci baris pengguna yang sama. Rotasi mencabut sesi lama dan membuat sesi dengan token baru dalam satu transaksi. Jika token yang sudah dirotasi dipakai lagi, seluruh sesi akun dicabut. Setelah pencabutan menyeluruh, penanda replay ditutup supaya token lama tetap ditolak tanpa bisa mencabut login baru berulang kali. Access token dari sesi yang dicabut langsung ditolak. [RFC 9700 tentang rotasi](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2)

Cookie `smartcv_refresh` memakai `HttpOnly`, `SameSite=Lax`, path `/api/v1/auth`, dan `Max-Age` berdasarkan sisa umur sesi. Cookie wajib memakai `Secure` di production. Mode HTTP loopback untuk pengembangan memakai `Secure=false`. Untuk penggunaan HTTPS dengan konfigurasi ini, frontend dan API perlu berada pada site yang sama agar browser dapat mengirim cookie Lax.

Frontend memakai `credentials: "include"` pada request berbasis cookie dan menyimpan access token sementara di memori. Refresh token ditangani browser lewat cookie. Refresh dan logout mewajibkan satu header `Origin` yang cocok dengan `FRONTEND_URL`. CORS mengizinkan origin eksplisit dan mendukung credentials. [Dokumentasi FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/)

## Endpoint

| Metode dan path | Perilaku |
|---|---|
| `POST /api/v1/auth/register` | Membuat akun dan profil atomik, 201 |
| `POST /api/v1/auth/login` | Mengembalikan JWT dan mengatur refresh cookie, 200 |
| `POST /api/v1/auth/refresh` | Merotasi refresh cookie dan mengembalikan JWT baru, 200 |
| `POST /api/v1/auth/logout` | Mencabut sesi dari refresh cookie dan menghapus cookie, 204 |
| `GET /api/v1/auth/me` | Mengembalikan informasi akun sendiri, 200 |
| `POST /api/v1/auth/change-password` | Memverifikasi password saat ini, menyimpan hash baru, dan mencabut seluruh sesi, 204 |
| `GET /api/v1/auth/sessions` | Menampilkan sesi aktif milik akun sendiri, 200 |
| `DELETE /api/v1/auth/sessions/{session_id}` | Mencabut sesi milik akun sendiri, 204 |
| `DELETE /api/v1/auth/sessions` | Mencabut seluruh sesi milik akun sendiri, 204 |
| `GET /api/v1/users/me` | Membaca profil dari identitas JWT, 200 |
| `PATCH /api/v1/users/me` | Memperbarui display name, headline, locale, zona waktu, atau URL avatar akun sendiri, 200 |
| `POST /api/v1/users/me/deactivate` | Memverifikasi password dan menonaktifkan akun serta mencabut sesi, 204 |

Error berbentuk `{"error":{"code":"…","message":"…"}}`. Status 401 mencakup kredensial atau token yang ditolak, 403 untuk Origin yang ditolak, 404 untuk sesi yang tidak tersedia bagi akun, 409 untuk email duplikat saat registrasi, dan 422 untuk input yang gagal validasi. Respons dan log menghindari password, token, hash, dan detail mentah exception.

## Reset password dan pengujian

Reset password publik belum aktif. Service internal menyediakan permintaan reset, pembuatan token, hashing, validasi masa berlaku, dan konsumsi atomik satu kali. Masa berlaku reset 15 menit. Pemakaian reset mengganti hash password dan mencabut sesi serta token reset lain. Aktivasi memerlukan adapter penyedia email yang menerapkan `PasswordResetSender`, kredensial penyedia, alamat pengirim yang terverifikasi, dan URL frontend HTTPS untuk tautan reset. Alur API reset belum didaftarkan dan tidak ada token yang dikirim ke pengguna pada tahap ini.

Jalankan perintah dari `apps/api`.

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest
python -m pytest -m integration
python -m ruff check .
python -m compileall app
python -m alembic current
```

Integration test memakai savepoint untuk commit di dalam test. Transaksi luar di-rollback setelah setiap test sehingga akun, sesi, profil, serta token reset pengujian tidak tersimpan. Tes memeriksa logika JWT, rotasi dan replay, revokasi, cookie, Origin, CORS, dan isolasi profil.
