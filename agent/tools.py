"""Tool untuk agen helpdesk.

user_id tidak pernah diambil dari argumen model. Nilainya diambil dari
config["configurable"]["user_id"] yang diisi aplikasi setelah login, sehingga
prompt injection tidak bisa membuat agen bertindak atas nama pengguna lain.
"""
from __future__ import annotations

import json

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langgraph.types import interrupt

from agent.mcp_client import call_tool
from memory import store
from rag.retriever import format_context, get_retriever
from skills.loader import get_skill


def _uid(config: RunnableConfig) -> str:
    return config["configurable"]["user_id"]


@tool
def search_kb(query: str) -> str:
    """Cari jawaban di SOP dan FAQ helpdesk IT. Hasil berisi label [n] dan sumber untuk sitasi."""
    chunks = get_retriever().search(query, k=4)
    return format_context(chunks) if chunks else "Tidak ada dokumen yang relevan."


@tool
def load_skill(name: str) -> str:
    """Muat langkah lengkap sebuah skill SOP, misalnya 'reset-password' atau 'vpn-troubleshoot'."""
    return get_skill(name) or f"Skill '{name}' tidak ditemukan."


@tool
def verify_user(nik: str, phone_last4: str, config: RunnableConfig) -> str:
    """Verifikasi identitas pengguna yang sedang chat dengan NIK dan 4 digit terakhir nomor HP."""
    return call_tool("verify_user", {"user_id": _uid(config), "nik": nik, "phone_last4": phone_last4})


@tool
def get_ticket_status(ticket_id: str, config: RunnableConfig) -> str:
    """Cek status satu tiket milik pengguna yang sedang chat, format TKT-0000."""
    return call_tool("get_ticket", {"user_id": _uid(config), "ticket_id": ticket_id})


@tool
def list_my_tickets(config: RunnableConfig) -> str:
    """Daftar tiket terbaru milik pengguna yang sedang chat."""
    return call_tool("list_user_tickets", {"user_id": _uid(config), "limit": 5})


@tool
def create_ticket(title: str, description: str, category: str, priority: str, config: RunnableConfig) -> str:
    """Buat tiket untuk pengguna yang sedang chat.
    category: akun, jaringan, email, hardware, software, akses, meeting, keamanan, data.
    priority: rendah, sedang, tinggi, kritis."""
    return call_tool(
        "create_ticket",
        {"user_id": _uid(config), "title": title, "description": description, "category": category, "priority": priority},
    )


@tool
def reset_password(ticket_id: str, config: RunnableConfig) -> str:
    """AKSI BERISIKO: reset password pengguna yang sedang chat. Butuh tiket kategori akun dan persetujuan admin IT.
    Panggil hanya setelah verify_user berhasil."""
    user_id = _uid(config)
    # Titik persetujuan manusia: graph berhenti di sini dan state disimpan di checkpoint.
    decision = interrupt(
        {"action": "reset_password", "user_id": user_id, "ticket_id": ticket_id,
         "question": f"Setujui reset password {user_id} untuk tiket {ticket_id}?"}
    )
    if not isinstance(decision, dict) or not decision.get("approved"):
        reason = decision.get("reason", "") if isinstance(decision, dict) else ""
        return f"Admin IT menolak reset password. {reason}".strip()
    return call_tool(
        "reset_password",
        {"user_id": user_id, "ticket_id": ticket_id,
         "approval_token": decision.get("token", ""), "approved_by": decision.get("admin", "admin")},
    )


@tool
def remember_fact(key: str, value: str, config: RunnableConfig) -> str:
    """Simpan fakta jangka panjang tentang pengguna. key: perangkat, os, lokasi, masalah_berulang, kontak_preferensi.
    Jangan pernah menyimpan password, OTP, PIN, atau NIK."""
    try:
        return f"Memori {store.remember(_uid(config), key, value)}: {key}"
    except store.MemoryPolicyError as e:
        return f"Ditolak aturan memori: {e}"


@tool
def forget_facts(config: RunnableConfig, key: str = "") -> str:
    """Hapus memori pengguna. Kosongkan key untuk menghapus semua. Pakai saat pengguna meminta dilupakan."""
    n = store.forget(_uid(config), key or None)
    return json.dumps({"deleted": n})


TOOLS = [search_kb, load_skill, verify_user, get_ticket_status, list_my_tickets, create_ticket,
         reset_password, remember_fact, forget_facts]
RISKY_TOOLS = {"reset_password"}
