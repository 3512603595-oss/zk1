from datetime import datetime

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import ALLOWED_MODELS
from ..database import get_db
from ..deps import get_current_user, get_deepseek_client
from ..errors import ApiError
from ..models import Conversation, Message, User
from ..schemas import ChatStreamRequest
from ..services.chat_builder import build_upstream_messages
from ..services.chat_service import run_chat_stream
from ..services.deepseek import DeepSeekClient

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/stream")
def chat_stream(
    payload: ChatStreamRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ds: DeepSeekClient = Depends(get_deepseek_client),
):
    if not user.api_key:
        raise ApiError(
            400,
            "API_KEY_NOT_SET",
            "请先在左下角「更换 API Key」中填写你的 DeepSeek API Key",
        )
    conv = db.get(Conversation, payload.conversation_id)
    if conv is None or conv.user_id != user.id:
        raise ApiError(404, "CONVERSATION_NOT_FOUND", "会话不存在")

    user_message_id: int | None = None
    thinking = payload.thinking
    web_search = payload.web_search

    if payload.regenerate:
        last = db.scalars(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.id.desc())
            .limit(1)
        ).first()
        if last is None or last.role != "assistant":
            raise ApiError(400, "REGENERATE_UNAVAILABLE", "没有可重新生成的回答")
        model = last.model or "deepseek-flash"
        if model not in ALLOWED_MODELS:
            model = "deepseek-flash"
        thinking = bool(last.thinking_enabled)
        web_search = bool(last.web_search_enabled)
        db.delete(last)
        db.commit()
    else:
        content = (payload.content or "").strip()
        if not content:
            raise ApiError(400, "MESSAGE_EMPTY", "消息内容不能为空")
        if len(content) > 8000:
            raise ApiError(400, "MESSAGE_TOO_LONG", "消息过长（最多 8000 字）")
        model = payload.model or "deepseek-flash"
        if model not in ALLOWED_MODELS:
            raise ApiError(400, "INVALID_MODEL", "不支持的模型")
        if web_search and model != "deepseek-flash":
            raise ApiError(
                400, "WEB_SEARCH_REQUIRES_FLASH", "联网搜索仅支持 DeepSeek-V4.1-Flash 模型"
            )
        msg = Message(conversation_id=conv.id, role="user", content=content)
        db.add(msg)
        db.flush()
        user_message_id = msg.id
        conv.model = model
        conv.updated_at = datetime.now()
        db.commit()

    history = db.scalars(
        select(Message).where(Message.conversation_id == conv.id).order_by(Message.id.asc())
    ).all()
    last_user = next((m for m in reversed(history) if m.role == "user"), None)
    if last_user is None:
        raise ApiError(400, "REGENERATE_UNAVAILABLE", "没有可重新生成的回答")
    enable_title = not any(m.role == "assistant" for m in history)

    upstream_payload = {
        "model": model,
        "messages": build_upstream_messages(history, tools_enabled=web_search),
        "stream": True,
        "thinking": {"type": "enabled" if thinking else "disabled"},
    }
    if web_search:
        upstream_payload["tools"] = [{"type": "deepseek_web_search"}]
    if enable_title and model == "deepseek-flash":
        # 实测：title 生成仅支持 deepseek-flash，v4 Pro 携带会返回 400；
        # v4 Pro 首轮不传 title，由 make_fallback_title 回退生成标题。
        upstream_payload["title"] = {"enabled": True}

    return StreamingResponse(
        run_chat_stream(
            conversation_id=conv.id,
            user_message_id=user_message_id,
            regenerate=payload.regenerate,
            api_key=user.api_key,
            upstream_payload=upstream_payload,
            enable_title=enable_title,
            fallback_title_source=last_user.content,
            model=model,
            thinking=thinking,
            web_search=web_search,
            deepseek=ds,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
