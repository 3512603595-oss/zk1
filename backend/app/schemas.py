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
