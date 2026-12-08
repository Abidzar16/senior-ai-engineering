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
