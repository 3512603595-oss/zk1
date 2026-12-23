def test_register_returns_token_and_user(client):
    r = client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
    assert r.status_code == 200
    body = r.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["username"] == "alice"
    assert body["user"]["has_api_key"] is False
    assert body["user"]["api_key_masked"] is None
    assert "password_hash" not in body["user"]


def test_register_duplicate_username_conflict(client):
    client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
    r = client.post("/api/auth/register", json={"username": "alice", "password": "other123"})
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "USERNAME_TAKEN"


def test_register_validation(client):
    bad_username = client.post("/api/auth/register", json={"username": "a b", "password": "secret123"})
    assert bad_username.status_code == 422
    short_password = client.post("/api/auth/register", json={"username": "alice", "password": "123"})
    assert short_password.status_code == 422


def test_login_success_and_failures(client):
    client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
    ok = client.post("/api/auth/login", json={"username": "alice", "password": "secret123"})
    assert ok.status_code == 200
    assert ok.json()["access_token"]

    bad = client.post("/api/auth/login", json={"username": "alice", "password": "nope123"})
    assert bad.status_code == 401
    assert bad.json()["detail"]["code"] == "INVALID_CREDENTIALS"

    ghost = client.post("/api/auth/login", json={"username": "nobody", "password": "secret123"})
    assert ghost.status_code == 401
    assert ghost.json()["detail"]["code"] == "INVALID_CREDENTIALS"


def test_me(client, auth_headers):
    headers = auth_headers("alice")
    r = client.get("/api/auth/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["username"] == "alice"

    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401
