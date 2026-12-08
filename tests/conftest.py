"""Fixture bersama. Setiap tes memakai database SQLite sementara, bukan data/*.db."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402


@pytest.fixture
def tickets_db(tmp_path, monkeypatch):
    """Database tiket tiruan (15 pengguna, 50 tiket) di folder sementara."""
    from scripts import make_dummy_data

    monkeypatch.setattr(config, "TICKETS_DB", tmp_path / "tickets.db")
    make_dummy_data.main()
    return config.TICKETS_DB


@pytest.fixture
def isolated_data(tmp_path, monkeypatch, tickets_db):
    """Semua database (tiket, memori, checkpoint) di folder sementara, juga untuk subprocess server MCP."""
    monkeypatch.setenv("TICKETS_DB", str(tickets_db))
    monkeypatch.setattr(config, "MEMORY_DB", tmp_path / "memory.db")
    monkeypatch.setattr(config, "CHECKPOINT_DB", tmp_path / "checkpoints.db")
    return tmp_path


@pytest.fixture(autouse=True)
def no_langfuse(monkeypatch):
    """Tes tidak pernah mengirim trace ke Langfuse, walaupun kuncinya ada di file env."""
    monkeypatch.setattr(config, "LANGFUSE_ENABLED", False)
