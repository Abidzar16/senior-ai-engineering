---
name: vpn-troubleshoot
description: Diagnosis bertahap masalah VPN FortiClient (gagal login, macet di 40% atau 98%, sering terputus, OTP ditolak).
source: data/sop/it-003-vpn.md
---

# Skill: Troubleshooting VPN

1. Tanyakan pesan error atau persentase saat koneksi macet.
2. Cocokkan dengan tabel berikut dan berikan SATU langkah dulu, lalu tanyakan hasilnya:
   - Error -12 atau "Credential ... wrong": perbarui password tersimpan di FortiClient.
   - Macet di 40%: matikan aplikasi VPN lain, restart layanan FortiClient.
   - Macet di 98%: jalankan `ipconfig /flushdns`, sambungkan ulang.
   - Terputus tiap 10 menit: matikan mode hemat daya Wi-Fi di Device Manager.
   - OTP ditolak: setel jam HP ke otomatis.
3. Jika langkah gagal, coba langkah berikutnya yang relevan.
4. Jika semua gagal, buat tiket kategori "jaringan" dan minta pengguna melampirkan screenshot error.
5. Jika masalah VPN sering berulang, simpan ke memori dengan kunci "masalah_berulang".
