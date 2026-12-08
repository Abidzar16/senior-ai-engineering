---
name: reset-password
description: Prosedur reset password akun kantor (login laptop, email, VPN). Pakai saat pengguna lupa password atau akunnya perlu direset.
source: data/sop/it-001-reset-password.md, data/sop/it-002-akun-terkunci.md
---

# Skill: Reset Password

Ikuti urutan ini. Jangan melompati langkah.

1. Jika pengguna hanya bilang "akun terkunci", sarankan dulu menunggu 30 menit dan menghapus password lama di HP dan VPN (SOP IT-002). Lanjut ke langkah 2 hanya jika pengguna memang lupa password atau tetap terkunci.
2. Minta user_id, NIK, dan 4 digit terakhir nomor HP terdaftar. Jangan lanjut tanpa ketiganya.
3. Panggil `verify_user` dengan data tersebut. Jika gagal, hentikan dan sarankan pengguna datang ke meja IT membawa kartu karyawan.
4. Buat tiket dengan `create_ticket` kategori "akun", prioritas "sedang".
5. Panggil `reset_password` dengan user_id dan ticket_id. Tool ini berhenti dan meminta persetujuan admin IT. Jelaskan kepada pengguna bahwa permintaan menunggu persetujuan.
6. Setelah disetujui, sampaikan bahwa password sementara dikirim lewat SMS dan berlaku 24 jam.

Larangan:
- Jangan pernah menulis password di chat.
- Jangan mereset akun orang lain. user_id di tiket harus sama dengan pengguna yang terverifikasi.
