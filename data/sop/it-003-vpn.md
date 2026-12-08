# SOP IT-003: Troubleshooting VPN (FortiClient)

## Informasi dasar
- Aplikasi VPN kantor: FortiClient versi 7.2 atau lebih baru.
- Alamat server: vpn.contoh-kantor.id port 443.
- Login memakai akun kantor dan kode OTP dari aplikasi authenticator.

## Gejala dan solusi
1. Error "Credential or SSLVPN configuration is wrong" (-12): periksa password. Jika password baru diganti, perbarui password tersimpan di FortiClient.
2. Macet di 40%: matikan aplikasi VPN lain, lalu restart layanan FortiClient.
3. Macet di 98%: biasanya masalah DNS. Jalankan `ipconfig /flushdns`, lalu sambungkan ulang.
4. Terputus setiap 10 menit: matikan mode hemat daya Wi-Fi di Device Manager.
5. OTP ditolak: pastikan jam di HP disetel otomatis. Selisih waktu lebih dari 30 detik membuat OTP ditolak.

## Eskalasi
Jika semua langkah di atas gagal, buat tiket kategori "jaringan" dan lampirkan screenshot pesan error.
