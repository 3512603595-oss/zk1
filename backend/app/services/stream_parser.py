import json


def format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


class ChatStreamAccumulator:
    """把 DeepSeek Chat Completions 的流式 chunk 转成前端 SSE 事件并累计结果。"""

    def __init__(self) -> None:
        self.content = ""
        self.reasoning_content = ""
        self._step_reasoning = ""
        self._has_step_events = False
        self.server_tool_calls = None
        self.annotations = None
        self.title = None
        self.finish_reason = None
        self.usage = None

    @property
    def final_reasoning(self) -> str:
        if self._has_step_events:
            return self._step_reasoning
        return self.reasoning_content

    def feed(self, chunk: dict) -> list[tuple[str, dict]]:
        events: list[tuple[str, dict]] = []
        if not isinstance(chunk, dict):
            return events
        usage = chunk.get("usage")
        if usage is not None:
            self.usage = usage
        choices = chunk.get("choices") or []
        if not choices:
            return events
        choice = choices[0] or {}
        delta = choice.get("delta") or {}
        rc = delta.get("reasoning_content")
        if rc:
            self.reasoning_content += rc
            self._step_reasoning += rc
            events.append(("reasoning", {"delta": rc}))
        content = delta.get("content")
        if content:
            self.content += content
            events.append(("content", {"delta": content}))
        ste = choice.get("server_tool_event")
        if isinstance(ste, dict):
            stype = ste.get("type")
            if stype == "step_reasoning_done":
                self._has_step_events = True
                self._step_reasoning = ""
                events.append(("search", {"type": "step_reasoning_done", "step": ste.get("step")}))
            elif stype in ("call_started", "call_completed"):
                events.append(
                    ("search", {"type": stype, "step": ste.get("step"), "call": ste.get("call")})
                )
        if delta.get("annotations") is not None:
            self.annotations = delta.get("annotations")
        if delta.get("server_tool_calls") is not None:
            self.server_tool_calls = delta.get("server_tool_calls")
        if delta.get("title") is not None:
            self.title = delta.get("title")
        if choice.get("finish_reason") is not None:
            self.finish_reason = choice.get("finish_reason")
        return events
