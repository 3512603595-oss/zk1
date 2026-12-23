def test_create_conversation_defaults(client, auth_headers):
    h = auth_headers("alice")
    r = client.post("/api/conversations", json={}, headers=h)
    assert r.status_code == 200
    b = r.json()
    assert b["title"] == "新对话"
    assert b["model"] == "deepseek-flash"
    assert isinstance(b["id"], int)


def test_create_conversation_invalid_model(client, auth_headers):
    r = client.post("/api/conversations", json={"model": "gpt-5"}, headers=auth_headers())
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "INVALID_MODEL"


def test_list_only_own_and_sorted(client, auth_headers):
    h1, h2 = auth_headers("alice"), auth_headers("bob")
    c1 = client.post("/api/conversations", json={}, headers=h1).json()
    c2 = client.post("/api/conversations", json={}, headers=h1).json()
    client.post("/api/conversations", json={}, headers=h2)
    items = client.get("/api/conversations", headers=h1).json()["conversations"]
    assert [c["id"] for c in items] == [c2["id"], c1["id"]]


def test_rename_and_validation(client, auth_headers):
    h = auth_headers()
    cid = client.post("/api/conversations", json={}, headers=h).json()["id"]
    r = client.patch(f"/api/conversations/{cid}", json={"title": "昆明三天旅游规划"}, headers=h)
    assert r.status_code == 200
    assert r.json()["title"] == "昆明三天旅游规划"
    assert client.patch(f"/api/conversations/{cid}", json={"title": "   "}, headers=h).status_code == 422
    assert client.patch(f"/api/conversations/{cid}", json={"title": "x" * 101}, headers=h).status_code == 422


def test_cross_user_access_returns_404(client, auth_headers):
    h1, h2 = auth_headers("alice"), auth_headers("bob")
    cid = client.post("/api/conversations", json={}, headers=h1).json()["id"]
    assert client.patch(f"/api/conversations/{cid}", json={"title": "hack"}, headers=h2).status_code == 404
    assert client.delete(f"/api/conversations/{cid}", headers=h2).status_code == 404
    assert client.get(f"/api/conversations/{cid}/messages", headers=h2).status_code == 404
    assert client.get("/api/conversations/99999/messages", headers=h1).status_code == 404


def test_delete_conversation_cascades_messages(client, auth_headers):
    h = auth_headers()
    cid = client.post("/api/conversations", json={}, headers=h).json()["id"]
    from app.database import SessionLocal
    from app.models import Conversation, Message

    with SessionLocal() as db:
        db.add(Message(conversation_id=cid, role="user", content="hi"))
        db.commit()
    r = client.delete(f"/api/conversations/{cid}", headers=h)
    assert r.status_code == 200
    assert r.json() == {"ok": True}
    from sqlalchemy import func, select

    with SessionLocal() as db:
        assert db.get(Conversation, cid) is None
        assert (
            db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == cid))
            == 0
        )


def test_get_messages_history_shape(client, auth_headers):
    h = auth_headers()
    cid = client.post("/api/conversations", json={}, headers=h).json()["id"]
    from app.database import SessionLocal
    from app.models import Message

    with SessionLocal() as db:
        db.add_all(
            [
                Message(conversation_id=cid, role="user", content="q"),
                Message(
                    conversation_id=cid,
                    role="assistant",
                    content="a",
                    model="deepseek-flash",
                    status="done",
                ),
            ]
        )
        db.commit()
    b = client.get(f"/api/conversations/{cid}/messages", headers=h).json()
    assert b["conversation"]["id"] == cid
    assert [m["role"] for m in b["messages"]] == ["user", "assistant"]
    assert "reasoning_content" in b["messages"][1]
    assert "server_tool_calls" in b["messages"][1]


def test_conversations_require_auth(client):
    assert client.get("/api/conversations").status_code == 401
