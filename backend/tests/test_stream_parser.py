from app.services.stream_parser import ChatStreamAccumulator, format_sse


def test_format_sse_single_line_json():
    assert format_sse("content", {"delta": "你好"}) == 'event: content\ndata: {"delta": "你好"}\n\n'


def test_accumulator_streams_content_and_reasoning():
    acc = ChatStreamAccumulator()
    assert acc.feed({"choices": [{"delta": {"reasoning_content": "先想"}}]}) == [
        ("reasoning", {"delta": "先想"})
    ]
    assert acc.feed({"choices": [{"delta": {"content": "**答"}}]}) == [("content", {"delta": "**答"})]
    assert acc.feed({"choices": [{"delta": {}}]}) == []
    assert acc.feed({"choices": []}) == []
    assert (acc.reasoning_content, acc.content, acc.final_reasoning) == ("先想", "**答", "先想")


def test_accumulator_captures_final_chunk_fields():
    acc = ChatStreamAccumulator()
    acc.feed({"choices": [{"delta": {"content": "完"}}]})
    events = acc.feed(
        {
            "choices": [
                {
                    "delta": {
                        "title": "寒暄",
                        "annotations": [{"type": "url_citation"}],
                        "server_tool_calls": [{"index": 0}],
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {"total_tokens": 12},
        }
    )
    assert events == []
    assert acc.title == "寒暄"
    assert acc.finish_reason == "stop"
    assert acc.usage == {"total_tokens": 12}
    assert acc.annotations == [{"type": "url_citation"}]
    assert acc.server_tool_calls == [{"index": 0}]


def test_accumulator_search_events_and_final_reasoning():
    acc = ChatStreamAccumulator()
    assert acc.feed({"choices": [{"delta": {"reasoning_content": "查一下"}}]}) == [
        ("reasoning", {"delta": "查一下"})
    ]
    assert acc.feed({"choices": [{"server_tool_event": {"type": "step_reasoning_done", "step": 0}}]}) == [
        ("search", {"type": "step_reasoning_done", "step": 0})
    ]
    call = {
        "index": 0,
        "id": "c1",
        "type": "deepseek_web_search",
        "kind": "search",
        "action": {"type": "search", "queries": ["昆明天气"]},
    }
    ev = acc.feed({"choices": [{"server_tool_event": {"type": "call_started", "step": 0, "call": call}}]})
    assert ev == [("search", {"type": "call_started", "step": 0, "call": call})]
    done_call = {
        "index": 0,
        "id": "c1",
        "status": "completed",
        "sources": [{"url": "https://example.com", "title": "天气"}],
    }
    ev = acc.feed(
        {"choices": [{"server_tool_event": {"type": "call_completed", "step": 0, "call": done_call}}]}
    )
    assert ev == [("search", {"type": "call_completed", "step": 0, "call": done_call})]
    acc.feed({"choices": [{"delta": {"reasoning_content": "再确认"}}]})
    assert (acc.reasoning_content, acc.final_reasoning) == ("查一下再确认", "再确认")
