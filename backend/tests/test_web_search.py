import pytest

from tests.fakes import FakeDeepSeekClient
from tests.sse_helpers import read_sse

CALL_STARTED = {
    "index": 0,
    "id": "c1",
    "type": "deepseek_web_search",
    "kind": "search",
    "action": {"type": "search", "queries": ["昆明天气"]},
}
CALL_COMPLETED = {
    "index": 0,
    "id": "c1",
    "type": "deepseek_web_search",
    "kind": "search",
    "action": {"type": "search", "queries": ["昆明天气"]},
    "status": "completed",
    "sources": [{"url": "https://example.com", "title": "天气"}],
}
FINAL_CALLS = [{"index": 0, "reasoning_content": "先查一下", "calls": [CALL_COMPLETED]}]
ANNOTATIONS = [
    {
        "type": "url_citation",
        "url_citation": {
            "url": "https://example.com",
            "title": "天气",
            "start_index": 0,
            "end_index": 2,
        },
    }
]


def _search_chunks():
    return [
        {"choices": [{"delta": {"reasoning_content": "先查一下"}}]},
        {"choices": [{"server_tool_event": {"type": "step_reasoning_done", "step": 0}}]},
        {"choices": [{"server_tool_event": {"type": "call_started", "step": 0, "call": CALL_STARTED}}]},
        {"choices": [{"server_tool_event": {"type": "call_completed", "step": 0, "call": CALL_COMPLETED}}]},
        {"choices": [{"delta": {"reasoning_content": "已拿到结果"}}]},
        {
            "choices": [
                {
                    "delta": {
                        "content": "多云",
                        "annotations": ANNOTATIONS,
                        "server_tool_calls": FINAL_CALLS,
                        "title": "昆明天气",
                    },
                    "finish_reason": "stop",
                }
            ]
        },
    ]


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
    _bind_key(me["id"], api_key)
    r = client.post("/api/conversations", json={}, headers=headers)
    assert r.status_code == 200
    return headers, r.json()["id"]


def _override(fake):
    from app.deps import get_deepseek_client
    from app.main import app

    app.dependency_overrides[get_deepseek_client] = lambda: fake
    return fake


def _stream(client, headers, body):
    with client.stream("POST", "/api/chat/stream", json=body, headers=headers) as resp:
        assert resp.status_code == 200
        text = "".join(resp.iter_text())
    return read_sse(text)


def test_web_search_sends_tools_and_forwards_events(client, auth_headers):
    headers, cid = _setup(client, auth_headers)
    fake = _override(FakeDeepSeekClient(chunks=_search_chunks()))
    events = _stream(
        client,
        headers,
        {
            "conversation_id": cid,
            "content": "今天昆明天气",
            "model": "deepseek-flash",
            "thinking": True,
            "web_search": True,
        },
    )
    search_events = [d for n, d in events if n == "search"]
    assert [e["type"] for e in search_events] == ["step_reasoning_done", "call_started", "call_completed"]
    assert search_events[1]["call"]["action"]["queries"] == ["昆明天气"]
    assert search_events[2]["call"]["sources"][0]["url"] == "https://example.com"

    done = events[-1]
    assert done[0] == "done"
    assert done[1]["annotations"] == ANNOTATIONS
    assert done[1]["title"] == "昆明天气"

    payload = fake.probes[0]["payload"]
    assert payload["tools"] == [{"type": "deepseek_web_search"}]
    assert payload["thinking"] == {"type": "enabled"}

    from app.database import SessionLocal
    from app.models import Message

    with SessionLocal() as db:
        am = db.query(Message).filter_by(conversation_id=cid, role="assistant").one()
        assert am.web_search_enabled is True
        assert am.server_tool_calls == FINAL_CALLS
        assert am.annotations == ANNOTATIONS
        assert am.reasoning_content == "先查一下已拿到结果"
        assert am.final_reasoning == "已拿到结果"


def test_web_search_requires_flash(client, auth_headers):
    headers, cid = _setup(client, auth_headers)
    r = client.post(
        "/api/chat/stream",
        json={
            "conversation_id": cid,
            "content": "hi",
            "model": "deepseek-v4-pro",
            "web_search": True,
        },
        headers=headers,
    )
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "WEB_SEARCH_REQUIRES_FLASH"

    from app.database import SessionLocal
    from app.models import Message

    with SessionLocal() as db:
        assert db.query(Message).count() == 0


def test_multi_turn_with_tools_replays_reasoning_and_server_tool_calls(client, auth_headers):
    headers, cid = _setup(client, auth_headers)
    fake = _override(FakeDeepSeekClient())

    # 第 1 轮：思考 + 联网
    fake.chunks = _search_chunks()
    _stream(
        client,
        headers,
        {"conversation_id": cid, "content": "今天昆明天气", "thinking": True, "web_search": True},
    )

    # 第 2 轮：仍带 tools → 历史 assistant 必须带 reasoning_content 与 server_tool_calls
    fake.chunks = [{"choices": [{"delta": {"content": "继续答"}, "finish_reason": "stop"}]}]
    _stream(
        client,
        headers,
        {"conversation_id": cid, "content": "明天呢", "thinking": True, "web_search": True},
    )
    p2 = fake.probes[-1]["payload"]
    assert p2["tools"] == [{"type": "deepseek_web_search"}]
    assert p2["messages"][1] == {
        "role": "assistant",
        "content": "多云",
        "reasoning_content": "已拿到结果",
        "server_tool_calls": FINAL_CALLS,
    }

    # 第 3 轮：只思考、不联网（普通思考轮）
    fake.chunks = [
        {"choices": [{"delta": {"reasoning_content": "普通思考"}}]},
        {"choices": [{"delta": {"content": "普通答"}, "finish_reason": "stop"}]},
    ]
    _stream(
        client,
        headers,
        {"conversation_id": cid, "content": "随便聊聊", "thinking": True, "web_search": False},
    )

    # 第 4 轮：再次联网 → 普通思考轮带完整 reasoning_content；未思考轮带 ""
    fake.chunks = [{"choices": [{"delta": {"content": "四"}, "finish_reason": "stop"}]}]
    _stream(
        client,
        headers,
        {"conversation_id": cid, "content": "再查", "thinking": True, "web_search": True},
    )
    p4 = fake.probes[-1]["payload"]
    by_content = {m["content"]: m for m in p4["messages"] if m["role"] == "assistant"}
    assert by_content["普通答"]["reasoning_content"] == "普通思考"
    assert "server_tool_calls" not in by_content["普通答"]
    assert by_content["继续答"]["reasoning_content"] == ""
    assert "server_tool_calls" not in by_content["继续答"]


def test_multi_turn_without_tools_still_sends_tool_history(client, auth_headers):
    headers, cid = _setup(client, auth_headers)
    fake = _override(FakeDeepSeekClient())

    fake.chunks = _search_chunks()
    _stream(
        client,
        headers,
        {"conversation_id": cid, "content": "今天昆明天气", "thinking": True, "web_search": True},
    )
    fake.chunks = [{"choices": [{"delta": {"content": "二"}, "finish_reason": "stop"}]}]
    _stream(
        client,
        headers,
        {"conversation_id": cid, "content": "随便", "thinking": False, "web_search": False},
    )
    p2 = fake.probes[-1]["payload"]
    assert "tools" not in p2
    assert p2["messages"][1] == {
        "role": "assistant",
        "content": "多云",
        "reasoning_content": "已拿到结果",
        "server_tool_calls": FINAL_CALLS,
    }


def test_v4_pro_without_web_search_is_allowed(client, auth_headers):
    headers, cid = _setup(client, auth_headers)
    fake = _override(
        FakeDeepSeekClient(chunks=[{"choices": [{"delta": {"content": "好"}, "finish_reason": "stop"}]}])
    )
    events = _stream(
        client,
        headers,
        {
            "conversation_id": cid,
            "content": "hi",
            "model": "deepseek-v4-pro",
            "thinking": False,
            "web_search": False,
        },
    )
    assert events[-1][0] == "done"
    payload = fake.probes[0]["payload"]
    assert payload["model"] == "deepseek-v4-pro"
    assert "tools" not in payload

    from app.database import SessionLocal
    from app.models import Message

    with SessionLocal() as db:
        am = db.query(Message).filter_by(conversation_id=cid, role="assistant").one()
        assert am.model == "deepseek-v4-pro"


def test_v4_pro_first_turn_omits_title_and_falls_back(client, auth_headers):
    """实测：v4 Pro 不支持 title 生成（携带 title 参数会 400），首轮不传 title，用回退标题。"""
    headers, cid = _setup(client, auth_headers)
    fake = _override(
        FakeDeepSeekClient(chunks=[{"choices": [{"delta": {"content": "好"}, "finish_reason": "stop"}]}])
    )
    _stream(
        client,
        headers,
        {"conversation_id": cid, "content": "昆明三天旅游规划", "model": "deepseek-v4-pro"},
    )
    payload = fake.probes[0]["payload"]
    assert "title" not in payload
    assert "tools" not in payload

    from app.database import SessionLocal
    from app.models import Conversation

    with SessionLocal() as db:
        assert db.get(Conversation, cid).title == "昆明三天旅游规划"
