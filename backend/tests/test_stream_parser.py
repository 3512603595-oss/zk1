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
