import asyncio

import pytest

from app.services.deepseek import UpstreamHTTPError
from tests.fakes import FakeDeepSeekClient
from tests.sse_helpers import read_sse


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    from app.main import app

    app.dependency_overrides.clear()


def _bind_key(user_id, api_key):
    from app.database import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        user = db.get(User, user_id)
        user.api_key = api_key
        db.commit()


def _setup(client, auth_headers, api_key="sk-test", username="alice"):
    headers = auth_headers(username)
    me = client.get("/api/auth/me", headers=headers).json()
    if api_key is not None:
        _bind_key(me["id"], api_key)
    r = client.post("/api/conversations", json={}, headers=headers)
    assert r.status_code == 200
    return headers, r.json()["id"], me["id"]


def _override(fake):
    from app.deps import get_deepseek_client
    from app.main import app

    app.dependency_overrides[get_deepseek_client] = lambda: fake
    return fake


def _stream(client, headers, body):
    with client.stream("POST", "/api/chat/stream", json=body, headers=headers) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        text = "".join(resp.iter_text())
    return read_sse(text)


def test_chat_stream_normal_text_and_title(client, auth_headers):
    headers, cid, _ = _setup(client, auth_headers)
    fake = _override(
        FakeDeepSeekClient(
            chunks=[
                {"choices": [{"delta": {"content": "你好"}}]},
                {
                    "choices": [{"delta": {"content": "！", "title": "寒暄"}, "finish_reason": "stop"}],
                    "usage": {"total_tokens": 12},
                },
            ]
        )
    )
    events = _stream(
        client,
        headers,
        {"conversation_id": cid, "content": "你好呀", "model": "deepseek-flash", "thinking": False},
    )
    names = [e[0] for e in events]
    assert names[0] == "meta"
    assert names[-1] == "done"
    assert [d["delta"] for n, d in events if n == "content"] == ["你好", "！"]

    done = events[-1][1]
    assert done["conversation_id"] == cid
    assert done["title"] == "寒暄"
    assert done["finish_reason"] == "stop"
    assert isinstance(done["assistant_message_id"], int)

    from app.database import SessionLocal
    from app.models import Conversation, Message

    with SessionLocal() as db:
        conv = db.get(Conversation, cid)
        assert conv.title == "寒暄"
        assert conv.model == "deepseek-flash"
        msgs = db.query(Message).filter_by(conversation_id=cid).order_by(Message.id).all()
        assert [m.role for m in msgs] == ["user", "assistant"]
        assert msgs[1].content == "你好！"
        assert msgs[1].status == "done"
        assert msgs[1].model == "deepseek-flash"
        assert msgs[1].thinking_enabled is False

    probe = fake.probes[0]
    assert probe["api_key"] == "sk-test"
    payload = probe["payload"]
    assert payload["model"] == "deepseek-flash"
    assert payload["stream"] is True
    assert payload["thinking"] == {"type": "disabled"}
    assert payload["title"] == {"enabled": True}
    assert payload["messages"] == [{"role": "user", "content": "你好呀"}]
    assert "tools" not in payload


def test_chat_stream_thinking_reasoning_saved(client, auth_headers):
    headers, cid, _ = _setup(client, auth_headers)
    fake = _override(
        FakeDeepSeekClient(
            chunks=[
                {"choices": [{"delta": {"reasoning_content": "思"}}]},
                {"choices": [{"delta": {"reasoning_content": "考"}}]},
                {"choices": [{"delta": {"content": "答"}, "finish_reason": "stop"}]},
            ]
        )
    )
    events = _stream(client, headers, {"conversation_id": cid, "content": "问题", "thinking": True})
    names = [e[0] for e in events]
    assert names.index("reasoning") < names.index("content")
    assert "".join(d["delta"] for n, d in events if n == "reasoning") == "思考"

    from app.database import SessionLocal
    from app.models import Message

    with SessionLocal() as db:
        am = db.query(Message).filter_by(conversation_id=cid, role="assistant").one()
        assert am.reasoning_content == "思考"
        assert am.final_reasoning == "思考"
        assert am.thinking_enabled is True
    assert fake.probes[0]["payload"]["thinking"] == {"type": "enabled"}


def test_chat_stream_fallback_title_and_second_turn_no_title(client, auth_headers):
    headers, cid, _ = _setup(client, auth_headers)
    fake = _override(
        FakeDeepSeekClient(chunks=[{"choices": [{"delta": {"content": "回"}, "finish_reason": "stop"}]}])
    )
    _stream(client, headers, {"conversation_id": cid, "content": "  昆明  三天\n旅游规划  "})

    from app.database import SessionLocal
    from app.models import Conversation

    with SessionLocal() as db:
        assert db.get(Conversation, cid).title == "昆明 三天 旅游规划"

    fake.chunks = [{"choices": [{"delta": {"content": "二"}, "finish_reason": "stop"}]}]
    _stream(client, headers, {"conversation_id": cid, "content": "继续"})
    payload = fake.probes[1]["payload"]
    assert "title" not in payload
    assert payload["messages"] == [
        {"role": "user", "content": "昆明  三天\n旅游规划"},
        {"role": "assistant", "content": "回"},
        {"role": "user", "content": "继续"},
    ]


def test_chat_stream_upstream_401_emits_error_event(client, auth_headers):
    headers, cid, _ = _setup(client, auth_headers)
    _override(FakeDeepSeekClient(stream_error=UpstreamHTTPError(401, '{"error":{"message":"bad key"}}')))
    events = _stream(client, headers, {"conversation_id": cid, "content": "hi"})
    assert events[0][0] == "meta"
    assert events[-1][0] == "error"
    err = events[-1][1]
    assert err["code"] == "API_KEY_INVALID"
    assert "API Key 无效" in err["message"]
    assert isinstance(err["assistant_message_id"], int)

    from app.database import SessionLocal
    from app.models import Message

    with SessionLocal() as db:
        msgs = db.query(Message).filter_by(conversation_id=cid).order_by(Message.id).all()
        assert [m.role for m in msgs] == ["user", "assistant"]
        assert msgs[1].status == "error"
        assert msgs[1].content == ""


def test_chat_stream_validation_errors(client, auth_headers):
    headers, cid, _ = _setup(client, auth_headers)

    r = client.post("/api/chat/stream", json={"conversation_id": cid, "content": "   "}, headers=headers)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "MESSAGE_EMPTY"

    r = client.post("/api/chat/stream", json={"conversation_id": cid, "content": "x" * 8001}, headers=headers)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "MESSAGE_TOO_LONG"

    r = client.post(
        "/api/chat/stream",
        json={"conversation_id": cid, "content": "hi", "model": "gpt-x"},
        headers=headers,
    )
    assert r.status_code == 400 and r.json()["detail"]["code"] == "INVALID_MODEL"

    # 别人访问 alice 的会话
    bob_headers = auth_headers("bob")
    bob_me = client.get("/api/auth/me", headers=bob_headers).json()
    _bind_key(bob_me["id"], "sk-bob")
    r = client.post("/api/chat/stream", json={"conversation_id": cid, "content": "hi"}, headers=bob_headers)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "CONVERSATION_NOT_FOUND"

    # 未绑定 API Key 的用户
    charlie_headers = auth_headers("charlie")
    c2 = client.post("/api/conversations", json={}, headers=charlie_headers).json()["id"]
    r = client.post("/api/chat/stream", json={"conversation_id": c2, "content": "hi"}, headers=charlie_headers)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "API_KEY_NOT_SET"

    from app.database import SessionLocal
    from app.models import Message

    with SessionLocal() as db:
        assert db.query(Message).count() == 0


def test_chat_stream_regenerate_replaces_last_assistant(client, auth_headers):
    headers, cid, _ = _setup(client, auth_headers)
    fake = _override(
        FakeDeepSeekClient(chunks=[{"choices": [{"delta": {"content": "旧回答"}, "finish_reason": "stop"}]}])
    )
    first = _stream(client, headers, {"conversation_id": cid, "content": "问题"})
    old_id = first[-1][1]["assistant_message_id"]

    from app.database import SessionLocal
    from app.models import Conversation, Message

    with SessionLocal() as db:
        old_title = db.get(Conversation, cid).title

    fake.chunks = [{"choices": [{"delta": {"content": "新回答"}, "finish_reason": "stop"}]}]
    events = _stream(client, headers, {"conversation_id": cid, "regenerate": True})
    assert events[0][0] == "meta" and events[0][1]["regenerate"] is True
    assert events[-1][0] == "done"
    assert fake.probes[1]["payload"]["messages"] == [{"role": "user", "content": "问题"}]

    with SessionLocal() as db:
        assert db.get(Message, old_id) is None
        ams = db.query(Message).filter_by(conversation_id=cid, role="assistant").all()
        assert len(ams) == 1 and ams[0].content == "新回答"
        assert db.get(Conversation, cid).title == old_title


def test_chat_stream_regenerate_without_assistant_returns_400(client, auth_headers):
    headers, cid, _ = _setup(client, auth_headers)
    r = client.post("/api/chat/stream", json={"conversation_id": cid, "regenerate": True}, headers=headers)
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "REGENERATE_UNAVAILABLE"


def test_chat_stream_finish_reason_length_reported(client, auth_headers):
    headers, cid, _ = _setup(client, auth_headers)
    _override(
        FakeDeepSeekClient(
            chunks=[{"choices": [{"delta": {"content": "截断"}, "finish_reason": "length"}]}]
        )
    )
    events = _stream(client, headers, {"conversation_id": cid, "content": "长"})
    assert events[-1][1]["finish_reason"] == "length"

    from app.database import SessionLocal
    from app.models import Message

    with SessionLocal() as db:
        am = db.query(Message).filter_by(conversation_id=cid, role="assistant").one()
        assert am.finish_reason == "length"
        assert am.status == "done"


def test_chat_stream_stop_saves_partial_assistant(client, auth_headers):
    headers, cid, _ = _setup(client, auth_headers)
    from app.database import SessionLocal
    from app.models import Message
    from app.services import chat_service

    with SessionLocal() as db:
        um = Message(conversation_id=cid, role="user", content="hi")
        db.add(um)
        db.commit()
        um_id = um.id

    fake = FakeDeepSeekClient(
        chunks=[
            {"choices": [{"delta": {"content": "第一段"}}]},
            {"choices": [{"delta": {"content": "第二段"}}]},
            {"choices": [{"delta": {"content": "第三段"}, "finish_reason": "stop"}]},
        ]
    )
    payload = {
        "model": "deepseek-flash",
        "messages": [{"role": "user", "content": "hi"}],
        "stream": True,
        "thinking": {"type": "disabled"},
    }

    async def run():
        agen = chat_service.run_chat_stream(
            conversation_id=cid,
            user_message_id=um_id,
            regenerate=False,
            api_key="sk-test",
            upstream_payload=payload,
            enable_title=False,
            fallback_title_source="hi",
            model="deepseek-flash",
            thinking=False,
            deepseek=fake,
        )
        async for chunk in agen:
            if '"第一段"' in chunk:
                break
        await agen.aclose()

    asyncio.run(run())
    with SessionLocal() as db:
        am = db.query(Message).filter_by(conversation_id=cid, role="assistant").one()
        assert am.status == "stopped"
        assert "第一段" in am.content
        assert "第二段" not in am.content


def test_chat_stream_stop_before_any_content_saves_nothing(client, auth_headers):
    headers, cid, _ = _setup(client, auth_headers)
    from app.database import SessionLocal
    from app.models import Message
    from app.services import chat_service

    with SessionLocal() as db:
        um = Message(conversation_id=cid, role="user", content="hi")
        db.add(um)
        db.commit()
        um_id = um.id

    fake = FakeDeepSeekClient(chunks=[{"choices": [{"delta": {"content": "x"}, "finish_reason": "stop"}]}])
    payload = {"model": "deepseek-flash", "messages": [], "stream": True, "thinking": {"type": "disabled"}}

    async def run():
        agen = chat_service.run_chat_stream(
            conversation_id=cid,
            user_message_id=um_id,
            regenerate=False,
            api_key="sk-test",
            upstream_payload=payload,
            enable_title=False,
            fallback_title_source="hi",
            model="deepseek-flash",
            thinking=False,
            deepseek=fake,
        )
        first = await agen.__anext__()
        assert first.startswith("event: meta")
        await agen.aclose()

    asyncio.run(run())
    with SessionLocal() as db:
        assert db.query(Message).filter_by(conversation_id=cid, role="assistant").count() == 0
