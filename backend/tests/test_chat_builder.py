from app.models import Message
from app.services.chat_builder import build_upstream_messages, make_fallback_title


def test_plain_history_and_tools_rule():
    msgs = [
        Message(conversation_id=1, role="user", content="q1"),
        Message(conversation_id=1, role="assistant", content="a1", reasoning_content="r1"),
        Message(conversation_id=1, role="user", content="q2"),
        Message(conversation_id=1, role="assistant", content="a2", reasoning_content=None),
    ]
    out = build_upstream_messages(msgs, tools_enabled=False)
    assert out[1] == {"role": "assistant", "content": "a1", "reasoning_content": "r1"}
    assert "reasoning_content" not in out[3]

    out = build_upstream_messages(msgs, tools_enabled=True)
    assert out[3]["reasoning_content"] == ""


def test_tool_calls_history_uses_final_reasoning():
    tc = [{"index": 0, "reasoning_content": "", "calls": []}]
    m = Message(
        conversation_id=1,
        role="assistant",
        content="a",
        reasoning_content="all",
        final_reasoning="last",
        server_tool_calls=tc,
    )
    assert build_upstream_messages([m], tools_enabled=False)[0] == {
        "role": "assistant",
        "content": "a",
        "reasoning_content": "last",
        "server_tool_calls": tc,
    }
    assert build_upstream_messages([m], tools_enabled=True)[0]["server_tool_calls"] == tc


def test_skips_empty_error_messages_and_keeps_stopped():
    msgs = [
        Message(conversation_id=1, role="assistant", content="", status="error"),
        Message(conversation_id=1, role="assistant", content="半截", status="stopped"),
        Message(conversation_id=1, role="user", content="q"),
    ]
    out = build_upstream_messages(msgs, tools_enabled=False)
    assert [m["role"] for m in out] == ["assistant", "user"]
    assert out[0]["content"] == "半截"


def test_fallback_title():
    assert make_fallback_title("  昆明  三天\n旅游规划  ") == "昆明 三天 旅游规划"
    assert make_fallback_title("一" * 30) == "一" * 20


def test_tools_enabled_seed_without_thinking_gets_empty_reasoning_content():
    m = Message(conversation_id=1, role="assistant", content="a", reasoning_content=None, status="done")
    out = build_upstream_messages([m], tools_enabled=True)
    assert out[0]["reasoning_content"] == ""
    assert "server_tool_calls" not in out[0]
