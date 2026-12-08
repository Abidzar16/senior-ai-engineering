"""Lapisan layanan sistem tiket tiruan (SQLite).

Server MCP memanggil modul ini. Semua validasi input ada di sini, sehingga
aturan yang sama berlaku untuk setiap pemanggil.
"""
import hmac
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

import config

CATEGORIES = {"akun", "jaringan", "email", "hardware", "software", "akses", "meeting", "keamanan", "data"}
PRIORITIES = {"rendah", "sedang", "tinggi", "kritis"}
TICKET_ID_RE = re.compile(r"^TKT-\d{4}$")
USER_ID_RE = re.compile(r"^U\d{3}$")
MAX_TITLE = 120
MAX_DESC = 2000
VERIFICATION_TTL = timedelta(minutes=15)  # verifikasi hanya berlaku sebentar dan untuk satu reset


class ValidationError(ValueError):
    """Input ditolak oleh aturan validasi."""


class ApprovalError(PermissionError):
    """Aksi berisiko dipanggil tanpa persetujuan admin yang sah."""


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.TICKETS_DB)
    conn.row_factory = sqlite3.Row
    # Tabel ini juga dibuat di sini supaya database lama tetap bisa dipakai tanpa dibuat ulang.
    conn.execute("CREATE TABLE IF NOT EXISTS verifications (user_id TEXT, verified_at TEXT, used_at TEXT)")
    return conn


def _now(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")


def _check_user(user_id: str) -> None:
    if not USER_ID_RE.match(user_id or ""):
        raise ValidationError("user_id harus berformat U000.")
    with closing(_conn()) as conn:
        if not conn.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,)).fetchone():
            raise ValidationError(f"Pengguna {user_id} tidak ditemukan.")


def verify_user(user_id: str, nik: str, phone_last4: str, now: datetime | None = None) -> dict:
    """Mencocokkan NIK dan 4 digit terakhir HP dengan direktori karyawan.

    Verifikasi yang berhasil dicatat. reset_password hanya jalan jika ada catatan ini.
    """
    _check_user(user_id)
    with closing(_conn()) as conn, conn:
        row = conn.execute("SELECT nik, phone_last4, name FROM users WHERE user_id = ?", (user_id,)).fetchone()
        ok = hmac.compare_digest(str(nik or ""), row["nik"]) and hmac.compare_digest(str(phone_last4 or ""), row["phone_last4"])
        if ok:
            conn.execute("INSERT INTO verifications (user_id, verified_at) VALUES (?, ?)", (user_id, _now(now)))
    # Jangan bocorkan data mana yang salah.
    return {"verified": ok, "name": row["name"] if ok else None}


def get_ticket(user_id: str, ticket_id: str) -> dict:
    """Tiket milik user_id. Tiket orang lain dijawab sama seperti tiket yang tidak ada, supaya tidak bisa dipetakan."""
    _check_user(user_id)
    if not TICKET_ID_RE.match(ticket_id or ""):
        raise ValidationError("ticket_id harus berformat TKT-0000.")
    with closing(_conn()) as conn:
        row = conn.execute("SELECT * FROM tickets WHERE ticket_id = ? AND user_id = ?", (ticket_id, user_id)).fetchone()
    if not row:
        raise ValidationError(f"Tiket {ticket_id} tidak ditemukan.")
    return dict(row)


def list_user_tickets(user_id: str, limit: int = 5) -> list[dict]:
    _check_user(user_id)
    limit = max(1, min(int(limit), 20))
    with closing(_conn()) as conn:
        rows = conn.execute(
            "SELECT ticket_id, title, category, priority, status, created_at FROM tickets "
            "WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def create_ticket(user_id: str, title: str, description: str, category: str, priority: str = "sedang") -> dict:
    _check_user(user_id)
    title, description = (title or "").strip(), (description or "").strip()
    if not title or len(title) > MAX_TITLE:
        raise ValidationError(f"Judul wajib diisi, maksimal {MAX_TITLE} karakter.")
    if len(description) > MAX_DESC:
        raise ValidationError(f"Deskripsi maksimal {MAX_DESC} karakter.")
    if category not in CATEGORIES:
        raise ValidationError(f"Kategori harus salah satu dari: {sorted(CATEGORIES)}.")
    if priority not in PRIORITIES:
        raise ValidationError(f"Prioritas harus salah satu dari: {sorted(PRIORITIES)}.")
    with closing(_conn()) as conn, conn:
        n = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        ticket_id = f"TKT-{n + 1:04d}"
        conn.execute(
            "INSERT INTO tickets (ticket_id, user_id, title, description, category, priority, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'open', ?)",
            (ticket_id, user_id, title, description, category, priority, _now()),
        )
    return get_ticket(user_id, ticket_id)


def reset_password(user_id: str, ticket_id: str, approval_token: str, approved_by: str,
                   now: datetime | None = None) -> dict:
    """Aksi berisiko. Butuh token admin yang sah, tiket akun milik pengguna, dan verifikasi identitas
    yang berhasil dalam VERIFICATION_TTL terakhir. Satu verifikasi hanya berlaku untuk satu reset."""
    if not hmac.compare_digest(approval_token or "", config.ADMIN_APPROVAL_TOKEN):
        raise ApprovalError("Persetujuan admin tidak sah. Reset password dibatalkan.")
    _check_user(user_id)
    ticket = get_ticket(user_id, ticket_id)  # tiket orang lain sudah ditolak di sini sebagai "tidak ditemukan"
    if ticket["category"] != "akun":
        raise ValidationError("Reset hanya boleh untuk tiket kategori akun milik pengguna yang sama.")
    ts = _now(now)
    with closing(_conn()) as conn, conn:
        since = _now((now or datetime.now(timezone.utc)) - VERIFICATION_TTL)
        verification = conn.execute(
            "SELECT rowid FROM verifications WHERE user_id = ? AND used_at IS NULL AND verified_at >= ? "
            "ORDER BY verified_at DESC LIMIT 1",
            (user_id, since),
        ).fetchone()
        if not verification:
            raise ApprovalError("Pengguna belum lolos verifikasi identitas dalam 15 menit terakhir. Reset password dibatalkan.")
        conn.execute("UPDATE verifications SET used_at = ? WHERE rowid = ?", (ts, verification["rowid"]))
        conn.execute(
            "UPDATE tickets SET status = 'resolved', resolution = ? WHERE ticket_id = ?",
            (f"Password direset, disetujui oleh {approved_by[:40]}. Password sementara dikirim lewat SMS.", ticket_id),
        )
        conn.execute(
            "INSERT INTO audit_log (ts, action, user_id, ticket_id, actor) VALUES (?, 'reset_password', ?, ?, ?)",
            (ts, user_id, ticket_id, approved_by[:40]),
        )
    # Password sementara tidak pernah dikembalikan ke agen (lihat SOP IT-001).
    return {"status": "ok", "message": "Password sementara dikirim lewat SMS ke nomor terdaftar.", "ticket_id": ticket_id}
