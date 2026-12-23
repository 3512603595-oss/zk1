from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import ALLOWED_MODELS
from ..database import get_db
from ..deps import get_current_user
from ..errors import ApiError
from ..models import Conversation, Message, User
from ..schemas import (
    ConversationCreate,
    ConversationListOut,
    ConversationMessagesOut,
    ConversationOut,
    ConversationUpdate,
    MessageOut,
)

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def _get_owned_conversation(conversation_id: int, user: User, db: Session) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise ApiError(404, "CONVERSATION_NOT_FOUND", "会话不存在")
    return conv


@router.get("", response_model=ConversationListOut)
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    ).all()
    return ConversationListOut(conversations=[ConversationOut.model_validate(c) for c in rows])


@router.post("", response_model=ConversationOut)
def create_conversation(
    payload: ConversationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model = payload.model or "deepseek-flash"
    if model not in ALLOWED_MODELS:
        raise ApiError(400, "INVALID_MODEL", "不支持的模型")
    conv = Conversation(user_id=user.id, title="新对话", model=model)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ConversationOut.model_validate(conv)


@router.patch("/{conversation_id}", response_model=ConversationOut)
def rename_conversation(
    conversation_id: int,
    payload: ConversationUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _get_owned_conversation(conversation_id, user, db)
    conv.title = payload.title
    db.commit()
    db.refresh(conv)
    return ConversationOut.model_validate(conv)


@router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _get_owned_conversation(conversation_id, user, db)
    db.delete(conv)
    db.commit()
    return {"ok": True}


@router.get("/{conversation_id}/messages", response_model=ConversationMessagesOut)
def get_messages(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _get_owned_conversation(conversation_id, user, db)
    msgs = db.scalars(
        select(Message).where(Message.conversation_id == conv.id).order_by(Message.id.asc())
    ).all()
    return ConversationMessagesOut(
        conversation=ConversationOut.model_validate(conv),
        messages=[MessageOut.model_validate(m) for m in msgs],
    )
