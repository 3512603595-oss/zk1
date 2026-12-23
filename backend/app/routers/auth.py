import hashlib

import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_deepseek_client
from ..errors import ApiError
from ..models import User
from ..schemas import (
    LoginByKeyRequest,
    LoginByKeyResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
    serialize_user,
)
from ..security import create_access_token, hash_password, verify_password
from ..services.deepseek import DeepSeekClient, UpstreamHTTPError

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.scalar(select(User).where(User.username == payload.username))
    if existing is not None:
        raise ApiError(409, "USERNAME_TAKEN", "用户名已存在")
    user = User(username=payload.username, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "USERNAME_TAKEN", "用户名已存在")
    db.refresh(user)
    return TokenResponse(
        access_token=create_access_token(user.id),
        user=UserOut(**serialize_user(user)),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == payload.username))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise ApiError(401, "INVALID_CREDENTIALS", "用户名或密码错误")
    return TokenResponse(
        access_token=create_access_token(user.id),
        user=UserOut(**serialize_user(user)),
    )


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut(**serialize_user(user))


@router.post("/login-by-key", response_model=LoginByKeyResponse)
async def login_by_key(
    payload: LoginByKeyRequest,
    db: Session = Depends(get_db),
    ds: DeepSeekClient = Depends(get_deepseek_client),
):
    key = payload.api_key.strip()
    try:
        await ds.get_balance(key)
    except UpstreamHTTPError as exc:
        if exc.status_code in (401, 403):
            raise ApiError(400, "API_KEY_INVALID", "API Key 无效或已过期")
        raise ApiError(502, "UPSTREAM_ERROR", "DeepSeek 服务暂时不可用，请稍后重试")
    except httpx.HTTPError:
        raise ApiError(502, "UPSTREAM_ERROR", "DeepSeek 服务暂时不可用，请稍后重试")

    user = db.scalar(select(User).where(User.api_key == key))
    created = False
    if user is None:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        username = f"user_{digest[:8]}"
        suffix = 8
        while db.scalar(select(User).where(User.username == username)) is not None:
            username = f"user_{digest[:8]}_{digest[suffix:suffix + 4]}"
            suffix += 4
        user = User(username=username, password_hash=None, api_key=key)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise ApiError(409, "API_KEY_IN_USE", "该 API Key 已被其他账号绑定")
        db.refresh(user)
        created = True

    return LoginByKeyResponse(
        access_token=create_access_token(user.id),
        user=UserOut(**serialize_user(user)),
        created=created,
    )
