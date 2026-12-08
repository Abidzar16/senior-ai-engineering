"""Membuat database tiket tiruan: 15 pengguna dan 50 tiket contoh.

Jalankan dari root repo: python -m scripts.make_dummy_data
Skrip ini menghapus dan membuat ulang data/tickets.db.
"""
import random
import sqlite3
from datetime import datetime, timedelta, timezone

import config

USERS = [
    ("U001", "Andi Pratama", "Keuangan"), ("U002", "Budi Santoso", "Pemasaran"),
    ("U003", "Citra Lestari", "HR"), ("U004", "Dewi Anggraini", "Operasional"),
    ("U005", "Eko Wibowo", "Keuangan"), ("U006", "Fitri Handayani", "Legal"),
    ("U007", "Gilang Ramadhan", "IT"), ("U008", "Hana Putri", "Pemasaran"),
    ("U009", "Irfan Hakim", "Operasional"), ("U010", "Joko Susilo", "Pengadaan"),
    ("U011", "Kartika Sari", "HR"), ("U012", "Lukman Hidayat", "Keuangan"),
    ("U013", "Maya Kusuma", "Legal"), ("U014", "Nanda Saputra", "Operasional"),
    ("U015", "Oki Firmansyah", "Pengadaan"),
]

TEMPLATES = [
    ("VPN macet di 98%", "jaringan", "sedang"),
    ("Tidak bisa login laptop, akun terkunci", "akun", "tinggi"),
    ("Lupa password email", "akun", "sedang"),
    ("Outlook tidak sinkron", "email", "sedang"),
    ("Mailbox penuh", "email", "rendah"),
    ("Printer lantai 2 tidak muncul", "hardware", "rendah"),
    ("Laptop sangat lambat", "hardware", "sedang"),
    ("Minta instalasi Tableau", "software", "rendah"),
    ("Minta akses folder Keuangan", "akses", "sedang"),
    ("Layar ruang rapat tidak tampil", "meeting", "sedang"),
    ("Menerima email mencurigakan", "keamanan", "tinggi"),
    ("File laporan terhapus", "data", "tinggi"),
]


def main() -> None:
    random.seed(42)
    config.TICKETS_DB.parent.mkdir(parents=True, exist_ok=True)
    config.TICKETS_DB.unlink(missing_ok=True)
    conn = sqlite3.connect(config.TICKETS_DB)
    conn.executescript(
        """
        CREATE TABLE users (user_id TEXT PRIMARY KEY, name TEXT, department TEXT, nik TEXT, phone_last4 TEXT);
        CREATE TABLE tickets (
            ticket_id TEXT PRIMARY KEY, user_id TEXT REFERENCES users(user_id), title TEXT, description TEXT,
            category TEXT, priority TEXT, status TEXT, created_at TEXT, resolution TEXT
        );
        CREATE TABLE audit_log (ts TEXT, action TEXT, user_id TEXT, ticket_id TEXT, actor TEXT);
        """
    )
    for i, (uid, name, dept) in enumerate(USERS, start=1):
        conn.execute("INSERT INTO users VALUES (?, ?, ?, ?, ?)", (uid, name, dept, f"2024{i:04d}", f"{1000 + i * 37}"))

    start = datetime(2026, 9, 1, tzinfo=timezone.utc)
    for n in range(1, 51):
        title, cat, prio = random.choice(TEMPLATES)
        uid = random.choice(USERS)[0]
        created = start + timedelta(hours=random.randint(0, 2000))
        status = random.choices(["open", "in_progress", "resolved"], weights=[2, 2, 6])[0]
        conn.execute(
            "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (f"TKT-{n:04d}", uid, title, f"{title}. Dilaporkan oleh {uid}.", cat, prio, status,
             created.isoformat(timespec="seconds"), "Selesai sesuai SOP." if status == "resolved" else None),
        )
    conn.commit()
    conn.close()
    print(f"Database dibuat: {config.TICKETS_DB} (15 pengguna, 50 tiket)")


if __name__ == "__main__":
    main()
