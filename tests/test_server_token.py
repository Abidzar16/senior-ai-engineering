"""Server MCP tidak boleh menyala dengan token persetujuan yang kosong atau bawaan dari repo publik."""
import pytest

from mcp_server import server


@pytest.mark.parametrize("token", ["", "ganti-token-ini"])
def test_server_refuses_an_empty_or_default_approval_token(token):
    with pytest.raises(SystemExit, match="ADMIN_APPROVAL_TOKEN"):
        server.require_strong_token(token)


def test_server_accepts_a_random_approval_token():
    server.require_strong_token("3f9c1a7be0d24c55a8e61b2f0c9d7e44")
