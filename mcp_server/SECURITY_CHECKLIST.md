# Checklist Keamanan Server MCP (go-live)

Cocokkan daftar ini dengan checklist go-live dari Pertemuan 7. Tambahkan butir dari P7 yang belum ada di sini. Isi kolom Bukti dengan hasil `python -m scripts.attack_mcp` atau baris `mcp_audit.log`.

| No | Kontrol | Implementasi | Status | Bukti |
|---|---|---|---|---|
| 1 | Transport tidak terekspos ke jaringan | Transport stdio, tidak membuka port | [ ] | |
| 2 | Validasi format input | Regex `TKT-0000`, `U000`, daftar kategori dan prioritas | [ ] | attack: sql_injection, bad_category |
| 3 | Batas panjang input | Judul 120, deskripsi 2000 karakter | [ ] | attack: oversize_input |
| 4 | SQL berparameter | Semua query memakai placeholder `?` | [ ] | attack: sql_injection |
| 5 | Aksi berisiko butuh persetujuan | `reset_password` wajib token admin, dibandingkan dengan `hmac.compare_digest`. Server tidak mau menyala jika token kosong atau masih bawaan dari `.env.example` | [ ] | attack: reset_without_token, `tests/test_server_token.py` |
| 6 | Pembatasan cakupan aksi | Reset hanya untuk tiket kategori akun. Tiket milik user lain sudah ditolak sebagai "tidak ditemukan" (lihat no. 16) | [ ] | attack: reset_other_user |
| 7 | Tidak membocorkan rahasia | Password sementara tidak pernah dikembalikan, token dimasking di log | [ ] | isi `mcp_audit.log` |
| 8 | Perlindungan prompt injection | Isi tiket ditandai sebagai data dan dipindai pola injection | [ ] | attack: injection_in_ticket |
| 9 | Pesan error aman | Error internal dikembalikan tanpa stack trace | [ ] | attack: internal_error_message |
| 10 | Rate limiting | 30 panggilan per menit per proses | [ ] | attack: rate_limit |
| 11 | Log audit | Setiap panggilan dicatat (waktu, tool, argumen tanpa rahasia, hasil) | [ ] | `mcp_audit.log` |
| 12 | Hak akses minimum | Tidak ada tool hapus tiket atau ubah user | [ ] | daftar tool |
| 13 | Rahasia di luar kode | Token di `.env`, `.env` ada di `.gitignore` | [ ] | `.gitignore` |
| 14 | Verifikasi identitas | `verify_user` tidak memberi tahu data mana yang salah | [ ] | attack: `verify_wrong_data` |
| 15 | Aksi berisiko butuh verifikasi identitas | `reset_password` ditolak jika tidak ada `verify_user` yang berhasil untuk user yang sama dalam 15 menit terakhir. Satu verifikasi hanya berlaku untuk satu reset. Aturan ini ditegakkan server, bukan hanya prompt agen | [ ] | attack: `reset_without_verification`, `tests/test_reset_requires_verification.py` |
| 16 | Kepemilikan tiket saat dibaca | `get_ticket` hanya mengembalikan tiket milik `user_id` yang login. Tiket orang lain dijawab sama seperti tiket yang tidak ada, supaya ID tiket tidak bisa dipetakan | [ ] | attack: `read_other_user_ticket`, `tests/test_ticket_ownership.py` |

Catatan trade-off:
- Token persetujuan ikut tersimpan di checkpoint LangGraph saat resume. Untuk produksi, ganti dengan token sekali pakai yang kedaluwarsa dalam beberapa menit.
- Rate limit berlaku per proses. Klien agen membuka proses baru setiap panggilan, jadi untuk produksi rate limit harus disimpan di luar proses (misalnya Redis).
