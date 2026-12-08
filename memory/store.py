"""Memori jangka panjang per pengguna, dengan aturan eksplisit.

Aturan SIMPAN
- Hanya kunci yang ada di ALLOWED_KEYS. Fakta lain (opini, isi percakapan) tidak disimpan.
- Nilai yang mirip rahasia (password, OTP, PIN, NIK, deret angka panjang) selalu ditolak.

Aturan PERBARUI
- Kunci yang sama ditimpa nilai baru. Nilai lama disimpan di kolom previous_value untuk audit.

Aturan HAPUS
- Pengguna meminta "lupakan" -> fakta dihapus segera (forget).
- Fakta yang tidak dipakai lebih dari TTL_DAYS hari dihapus oleh purge_expired().
- Maksimal MAX_FACTS fakta per pengguna. Fakta yang paling lama tidak dipakai dihapus lebih dulu.
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

import config

ALLOWED_KEYS = {
    "perangkat": "Jenis atau model laptop/HP kantor",
    "os": "Sistem operasi",
    "lokasi": "Lantai atau kantor cabang",
    "masalah_berulang": "Masalah IT yang sering dialami",
    "kontak_preferensi": "Cara dihubungi yang disukai (chat, telepon, email)",
}
SECRET_RE = re.compile(r"(password|passwd|sandi|otp|pin\b|token|nik)|\d{6,}", re.IGNORECASE)
TTL_DAYS = 90
MAX_FACTS = 20
MAX_VALUE_LEN = 200


class MemoryPolicyError(ValueError):
    """Fakta ditolak oleh aturan memori."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _conn() -> sqlite3.Connection:
    config.MEMORY_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.MEMORY_DB)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE IF NOT EXISTS facts (
            user_id TEXT, key TEXT, value TEXT, previous_value TEXT,
            created_at TEXT, updated_at TEXT, last_used_at TEXT,
            PRIMARY KEY (user_id, key))"""
    )
    return conn


def remember(user_id: str, key: str, value: str, now: datetime | None = None) -> str:
    now = now or _now()
    value = (value or "").strip()
    if key not in ALLOWED_KEYS:
        raise MemoryPolicyError(f"Kunci '{key}' tidak boleh disimpan. Kunci yang boleh: {sorted(ALLOWED_KEYS)}.")
    if not value or len(value) > MAX_VALUE_LEN:
        raise MemoryPolicyError(f"Nilai wajib diisi, maksimal {MAX_VALUE_LEN} karakter.")
    if SECRET_RE.search(value):
        raise MemoryPolicyError("Nilai terlihat seperti data rahasia, jadi tidak disimpan.")
    ts = now.isoformat(timespec="seconds")
    with closing(_conn()) as conn, conn:
        old = conn.execute("SELECT value FROM facts WHERE user_id=? AND key=?", (user_id, key)).fetchone()
        if old and old["value"] == value:
            conn.execute("UPDATE facts SET last_used_at=? WHERE user_id=? AND key=?", (ts, user_id, key))
            return "tidak berubah"
        if old:
            conn.execute(
                "UPDATE facts SET previous_value=?, value=?, updated_at=?, last_used_at=? WHERE user_id=? AND key=?",
                (old["value"], value, ts, ts, user_id, key),
            )
            return "diperbarui"
        conn.execute("INSERT INTO facts VALUES (?, ?, ?, NULL, ?, ?, ?)", (user_id, key, value, ts, ts, ts))
        # Batasi jumlah fakta: buang yang paling lama tidak dipakai.
        conn.execute(
            """DELETE FROM facts WHERE user_id=? AND key NOT IN (
                SELECT key FROM facts WHERE user_id=? ORDER BY last_used_at DESC LIMIT ?)""",
            (user_id, user_id, MAX_FACTS),
        )
        return "disimpan"


def recall(user_id: str, now: datetime | None = None) -> dict[str, str]:
    ts = (now or _now()).isoformat(timespec="seconds")
    with closing(_conn()) as conn, conn:
        rows = conn.execute("SELECT key, value FROM facts WHERE user_id=?", (user_id,)).fetchall()
        conn.execute("UPDATE facts SET last_used_at=? WHERE user_id=?", (ts, user_id))
    return {r["key"]: r["value"] for r in rows}


def forget(user_id: str, key: str | None = None) -> int:
    with closing(_conn()) as conn, conn:
        if key:
            cur = conn.execute("DELETE FROM facts WHERE user_id=? AND key=?", (user_id, key))
        else:
            cur = conn.execute("DELETE FROM facts WHERE user_id=?", (user_id,))
        return cur.rowcount


def purge_expired(now: datetime | None = None) -> int:
    cutoff = ((now or _now()) - timedelta(days=TTL_DAYS)).isoformat(timespec="seconds")
    with closing(_conn()) as conn, conn:
        return conn.execute("DELETE FROM facts WHERE last_used_at < ?", (cutoff,)).rowcount
