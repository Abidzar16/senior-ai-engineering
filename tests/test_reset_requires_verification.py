"""Reset password hanya boleh jalan setelah pengguna lolos verify_user, dalam jendela waktu singkat."""
from datetime import datetime, timedelta, timezone

import pytest

import config
from mcp_server import tickets

U003 = {"user_id": "U003", "nik": "20240003", "phone_last4": "1111"}
T0 = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def account_ticket(tickets_db):
    return tickets.create_ticket("U003", "Lupa password", "Lupa password laptop.", "akun")["ticket_id"]


def _reset(ticket_id, now):
    return tickets.reset_password("U003", ticket_id, config.ADMIN_APPROVAL_TOKEN, "admin-uji", now=now)


def test_reset_is_refused_when_the_user_was_never_verified(account_ticket):
    with pytest.raises(tickets.ApprovalError, match="verifikasi"):
        _reset(account_ticket, now=T0)


def test_reset_succeeds_right_after_a_successful_verification(account_ticket):
    assert tickets.verify_user(**U003, now=T0)["verified"] is True

    assert _reset(account_ticket, now=T0 + timedelta(minutes=2))["status"] == "ok"


def test_failed_verification_does_not_unlock_reset(account_ticket):
    assert tickets.verify_user("U003", "20240003", "0000", now=T0)["verified"] is False

    with pytest.raises(tickets.ApprovalError, match="verifikasi"):
        _reset(account_ticket, now=T0 + timedelta(minutes=1))


def test_verification_expires_after_fifteen_minutes(account_ticket):
    tickets.verify_user(**U003, now=T0)

    with pytest.raises(tickets.ApprovalError, match="verifikasi"):
        _reset(account_ticket, now=T0 + timedelta(minutes=16))


def test_one_verification_allows_only_one_reset(account_ticket):
    tickets.verify_user(**U003, now=T0)
    _reset(account_ticket, now=T0 + timedelta(minutes=1))
    second = tickets.create_ticket("U003", "Lupa password lagi", "", "akun")["ticket_id"]

    with pytest.raises(tickets.ApprovalError, match="verifikasi"):
        _reset(second, now=T0 + timedelta(minutes=2))


def test_verifying_another_user_does_not_unlock_reset_for_u003(account_ticket):
    tickets.verify_user("U004", "20240004", str(1000 + 4 * 37), now=T0)

    with pytest.raises(tickets.ApprovalError, match="verifikasi"):
        _reset(account_ticket, now=T0 + timedelta(minutes=1))
