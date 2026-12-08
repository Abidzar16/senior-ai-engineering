"""Pengguna hanya boleh membaca tiket miliknya sendiri."""
import pytest

from mcp_server import tickets

# Dari data dummy (random.seed(42)): TKT-0020 milik U003, TKT-0042 milik U001.
OWN, OTHERS = "TKT-0020", "TKT-0042"


def test_user_can_read_own_ticket(tickets_db):
    assert tickets.get_ticket("U003", OWN)["ticket_id"] == OWN


def test_ticket_of_another_user_looks_like_a_missing_ticket(tickets_db):
    with pytest.raises(tickets.ValidationError) as other:
        tickets.get_ticket("U003", OTHERS)
    with pytest.raises(tickets.ValidationError) as missing:
        tickets.get_ticket("U003", "TKT-9999")

    assert str(other.value) == f"Tiket {OTHERS} tidak ditemukan."
    assert str(missing.value) == "Tiket TKT-9999 tidak ditemukan."
