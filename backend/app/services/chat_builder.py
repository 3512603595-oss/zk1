from ..models import Message


def build_upstream_messages(messages: list[Message], tools_enabled: bool) -> list[dict]:
    """按设计文档 §10.3 把库内消息拼成上游 messages。"""
    out: list[dict] = []
    for m in messages:
        if m.role == "user":
            out.append({"role": "user", "content": m.content or ""})
            continue
        if m.role != "assistant":
            continue
        content = m.content or ""
        if m.status == "error" and not content.strip():
            continue
        item: dict = {"role": "assistant", "content": content}
        if m.server_tool_calls:
            item["reasoning_content"] = (
                m.final_reasoning
                if m.final_reasoning is not None
                else (m.reasoning_content or "")
            )
            item["server_tool_calls"] = m.server_tool_calls
        elif tools_enabled:
            item["reasoning_content"] = m.reasoning_content or ""
        elif m.reasoning_content:
            item["reasoning_content"] = m.reasoning_content
        out.append(item)
    return out


def make_fallback_title(content: str, limit: int = 20) -> str:
    text = " ".join((content or "").split())
    return text[:limit]
