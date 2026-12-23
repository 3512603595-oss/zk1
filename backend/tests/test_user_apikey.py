import httpx
import pytest

from app.services.deepseek import UpstreamHTTPError
from tests.fakes import FakeDeepSeekClient

BALANCE = {
    "is_available": True,
    "balance_infos": [
        {
            "currency": "CNY",
            "total_balance": "11.87",
            "granted_balance": "0.00",
            "topped_up_balance": "11.87",
        }
    ],
}


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    from app.main import app

    app.dependency_overrides.clear()


def _override(fake):
    from app.deps import get_deepseek_client
    from app.main import app

    app.dependency_overrides[get_deepseek_client] = lambda: fake
    return fake


def test_get_balance_without_key_returns_unbound(client, auth_headers):
    headers = auth_headers()
    fake = _override(FakeDeepSeekClient(balance=BALANCE))
    r = client.get("/api/user/balance", headers=headers)
    assert r.status_code == 200
    b = r.json()
    assert b["has_api_key"] is False
    assert b["valid"] is False
    assert b["masked_key"] is None
    assert fake.probes == []


def test_bind_key_then_balance_and_me(client, auth_headers):
    headers = auth_headers()
    _override(FakeDeepSeekClient(balance=BALANCE))
    r = client.put("/api/user/api-key", json={"api_key": "sk-test1234abcd"}, headers=headers)
    assert r.status_code == 200
    b = r.json()
    assert b["has_api_key"] is True
    assert b["valid"] is True
    assert b["currency"] == "CNY"
    assert b["total_balance"] == "11.87"
    assert b["masked_key"] == "sk-****abcd"

    assert client.get("/api/user/balance", headers=headers).json() == b
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["has_api_key"] is True
    assert me["api_key_masked"] == "sk-****abcd"

    from app.database import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        assert db.query(User).one().api_key == "sk-test1234abcd"


def test_bind_invalid_key_returns_400_and_does_not_save(client, auth_headers):
    headers = auth_headers()
    fake = _override(
        FakeDeepSeekClient(balance_error=UpstreamHTTPError(401, '{"error":{"message":"bad"}}'))
    )
    r = client.put("/api/user/api-key", json={"api_key": "sk-bad"}, headers=headers)
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "API_KEY_INVALID"
    assert fake.probes[-1]["api_key"] == "sk-bad"

    from app.database import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        assert db.query(User).one().api_key is None


def test_bind_upstream_network_error_returns_502(client, auth_headers):
    headers = auth_headers()
    _override(FakeDeepSeekClient(balance_error=httpx.ConnectError("boom")))
    r = client.put("/api/user/api-key", json={"api_key": "sk-x"}, headers=headers)
    assert r.status_code == 502
    assert r.json()["detail"]["code"] == "UPSTREAM_ERROR"


def test_bind_key_bound_by_other_user_conflict(client, auth_headers):
    alice, bob = auth_headers("alice"), auth_headers("bob")
    _override(FakeDeepSeekClient(balance=BALANCE))
    assert (
        client.put("/api/user/api-key", json={"api_key": "sk-key-aaaa"}, headers=alice).status_code
        == 200
    )
    r = client.put("/api/user/api-key", json={"api_key": "sk-key-aaaa"}, headers=bob)
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "API_KEY_IN_USE"


def test_get_balance_invalid_key_returns_valid_false(client, auth_headers):
    headers = auth_headers()
    fake = _override(FakeDeepSeekClient(balance=BALANCE))
    client.put("/api/user/api-key", json={"api_key": "sk-key-aaaa"}, headers=headers)
    fake.balance_error = UpstreamHTTPError(401, "bad")
    r = client.get("/api/user/balance", headers=headers)
    assert r.status_code == 200
    b = r.json()
    assert b["valid"] is False
    assert b["error"]
    assert b["masked_key"] == "sk-****aaaa"


def test_login_by_key_existing_account(client, auth_headers):
    headers = auth_headers("alice")
    _override(FakeDeepSeekClient(balance=BALANCE))
    assert (
        client.put("/api/user/api-key", json={"api_key": "sk-key-aaaa"}, headers=headers).status_code
        == 200
    )
    r = client.post("/api/auth/login-by-key", json={"api_key": "sk-key-aaaa"})
    assert r.status_code == 200
    b = r.json()
    assert b["created"] is False
    assert b["user"]["username"] == "alice"
    assert b["access_token"]


def test_login_by_key_creates_account_when_unbound(client):
    fake = _override(FakeDeepSeekClient(balance=BALANCE))
    r = client.post("/api/auth/login-by-key", json={"api_key": "sk-brandnew-9999"})
    assert r.status_code == 200
    b = r.json()
    assert b["created"] is True
    assert b["user"]["username"].startswith("user_")
    assert b["user"]["has_api_key"] is True
    assert b["access_token"]

    from app.database import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        u = db.query(User).one()
        assert u.password_hash is None
        assert u.api_key == "sk-brandnew-9999"
        first_id = u.id

    r2 = client.post("/api/auth/login-by-key", json={"api_key": "sk-brandnew-9999"})
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["created"] is False
    assert b2["user"]["id"] == first_id
    assert fake.probes[-1]["api_key"] == "sk-brandnew-9999"


def test_login_by_key_invalid_returns_400(client):
    _override(
        FakeDeepSeekClient(balance_error=UpstreamHTTPError(401, '{"error":{"message":"bad"}}'))
    )
    r = client.post("/api/auth/login-by-key", json={"api_key": "sk-bad"})
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "API_KEY_INVALID"
