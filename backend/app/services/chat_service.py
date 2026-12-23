import asyncio
import json
from datetime import datetime
from typing import AsyncIterator, Callable

import httpx
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import Conversation, Message
from .chat_builder import make_fallback_title
from .deepseek import (
    DeepSeekClient,
    UpstreamHTTPError,
    UpstreamStreamError,
    _extract_error_message,
    map_upstream_error,
)
from .stream_parser import ChatStreamAccumulator, format_sse


async def run_chat_stream(
    *,
    conversation_id: int,
    user_message_id: int | None,
    regenerate: bool,
    api_key: str,
    upstream_payload: dict,
    enable_title: bool,
    fallback_title_source: str,
    model: str,
    thinking: bool,
    deepseek: DeepSeekClient,
    web_search: bool = False,
    session_factory: Callable[[], Session] = SessionLocal,
) -> AsyncIterator[str]:
    acc = ChatStreamAccumulator()
    status = "done"
    error_info: dict | None = None
    saved = False

    def persist(st: str) -> tuple[int | None, str | None]:
        nonlocal saved
        if st == "stopped" and not acc.content and not acc.reasoning_content:
            return None, None
        db = session_factory()
        try:
            msg = Message(
                conversation_id=conversation_id,
                role="assistant",
                content=acc.content,
                reasoning_content=acc.reasoning_content or None,
                final_reasoning=acc.final_reasoning or None,
                server_tool_calls=acc.server_tool_calls,
                annotations=acc.annotations,
                model=model,
                thinking_enabled=thinking,
                web_search_enabled=web_search,
                status=st,
                finish_reason=acc.finish_reason,
            )
            db.add(msg)
            db.flush()
            msg_id = msg.id
            new_title = None
            conv = db.get(Conversation, conversation_id)
            if conv is not None:
                conv.model = model
                conv.updated_at = datetime.now()
                if enable_title and st == "done":
                    candidate = (acc.title or "").strip() or make_fallback_title(
                        fallback_title_source
                    )
                    if candidate and (conv.title == "新对话" or not conv.title):
                        conv.title = candidate[:200]
                        new_title = conv.title
            db.commit()
            saved = True
            return msg_id, new_title
        finally:
            db.close()

    try:
        yield format_sse(
            "meta",
            {
                "conversation_id": conversation_id,
                "user_message_id": user_message_id,
                "regenerate": regenerate,
            },
        )
        try:
            async for chunk in deepseek.stream_chat(api_key, upstream_payload):
                if not isinstance(chunk, dict):
                    continue
                if chunk.get("error"):
                    raise UpstreamStreamError(
                        _extract_error_message(json.dumps(chunk, ensure_ascii=False))
                    )
                for name, data in acc.feed(chunk):
                    yield format_sse(name, data)
        except UpstreamHTTPError as exc:
            code, message = map_upstream_error(exc.status_code, exc.body_text)
            status = "error"
            error_info = {"code": code, "message": message}
        except UpstreamStreamError as exc:
            status = "error"
            error_info = {
                "code": "UPSTREAM_ERROR",
                "message": str(exc) or "DeepSeek 服务返回错误",
            }
        except httpx.HTTPError:
            status = "error"
            error_info = {
                "code": "UPSTREAM_ERROR",
                "message": "DeepSeek 服务暂时不可用，请稍后重试",
            }

        if status == "done":
            msg_id, new_title = persist("done")
            yield format_sse(
                "done",
                {
                    "assistant_message_id": msg_id,
                    "conversation_id": conversation_id,
                    "title": new_title or acc.title,
                    "finish_reason": acc.finish_reason,
                    "annotations": acc.annotations,
                    "usage": acc.usage,
                },
            )
        else:
            msg_id, _ = persist("error")
            yield format_sse("error", {**(error_info or {}), "assistant_message_id": msg_id})
    except (asyncio.CancelledError, GeneratorExit):
        if not saved:
            persist("stopped")
        raise
