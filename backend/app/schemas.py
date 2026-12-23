import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

USERNAME_RE = re.compile(r"^[\w一-鿿]{3,20}$")


class RegisterRequest(BaseModel):
    username: str
    password: str

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        v = v.strip()
        if not USERNAME_RE.fullmatch(v):
            raise ValueError("用户名须为 3-20 位字母、数字、下划线或中文，且不含空白")
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not (6 <= len(v) <= 64) or len(v.encode("utf-8")) > 72:
            raise ValueError("密码长度须为 6-64 个字符（且不超过 72 字节）")
        return v


class LoginRequest(BaseModel):
    username: str
    password: str

    @field_validator("username")
    @classmethod
    def strip_username(cls, v: str) -> str:
        return v.strip()


class UserOut(BaseModel):
    id: int
    username: str
    has_api_key: bool
    api_key_masked: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


def serialize_user(user) -> dict:
    from .security import mask_api_key

    return {
        "id": user.id,
        "username": user.username,
        "has_api_key": bool(user.api_key),
        "api_key_masked": mask_api_key(user.api_key),
    }


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    model: str
    created_at: datetime
    updated_at: datetime


class ConversationCreate(BaseModel):
    model: str | None = None


class ConversationUpdate(BaseModel):
    title: str

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        v = v.strip()
        if not (1 <= len(v) <= 100):
            raise ValueError("标题长度须为 1-100 个字符")
        return v


class ConversationListOut(BaseModel):
    conversations: list[ConversationOut]


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    reasoning_content: str | None = None
    server_tool_calls: list | None = None
    annotations: list | None = None
    model: str | None = None
    thinking_enabled: bool
    web_search_enabled: bool
    status: str
    finish_reason: str | None = None
    created_at: datetime


class ConversationMessagesOut(BaseModel):
    conversation: ConversationOut
    messages: list[MessageOut]


class ChatStreamRequest(BaseModel):
    conversation_id: int
    content: str | None = None
    model: str | None = None
    thinking: bool = False
    web_search: bool = False
    regenerate: bool = False


class ApiKeyUpdateRequest(BaseModel):
    api_key: str

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        v = v.strip()
        if not v or len(v) > 255:
            raise ValueError("API Key 不能为空且长度不超过 255")
        return v


class BalanceOut(BaseModel):
    has_api_key: bool
    valid: bool
    is_available: bool = False
    currency: str | None = None
    total_balance: str | None = None
    granted_balance: str | None = None
    topped_up_balance: str | None = None
    masked_key: str | None = None
    error: str | None = None


class LoginByKeyRequest(BaseModel):
    api_key: str

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("API Key 不能为空")
        return v


class LoginByKeyResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    created: bool
