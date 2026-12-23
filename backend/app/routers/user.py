import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_deepseek_client
from ..errors import ApiError
from ..models import User
from ..schemas import ApiKeyUpdateRequest, BalanceOut
from ..security import mask_api_key
from ..services.deepseek import DeepSeekClient, UpstreamHTTPError

router = APIRouter(prefix="/api/user", tags=["user"])


def parse_balance(data: dict) -> dict:
    infos = data.get("balance_infos") or []
    info = next((i for i in infos if i.get("currency") == "CNY"), infos[0] if infos else None)
    return {
        "is_available": bool(data.get("is_available")),
        "currency": info.get("currency") if info else None,
        "total_balance": info.get("total_balance") if info else None,
        "granted_balance": info.get("granted_balance") if info else None,
        "topped_up_balance": info.get("topped_up_balance") if info else None,
    }


@router.get("/balance", response_model=BalanceOut)
async def get_balance(
    user: User = Depends(get_current_user),
    ds: DeepSeekClient = Depends(get_deepseek_client),
):
    if not user.api_key:
        return BalanceOut(has_api_key=False, valid=False)
    masked = mask_api_key(user.api_key)
    try:
        data = await ds.get_balance(user.api_key)
    except UpstreamHTTPError as exc:
        if exc.status_code in (401, 403):
            return BalanceOut(has_api_key=True, valid=False, masked_key=masked, error="API Key 无效")
        raise ApiError(502, "UPSTREAM_ERROR", "余额查询失败，请稍后重试")
    except httpx.HTTPError:
        raise ApiError(502, "UPSTREAM_ERROR", "余额查询失败，请稍后重试")
    return BalanceOut(has_api_key=True, valid=True, masked_key=masked, **parse_balance(data))


@router.put("/api-key", response_model=BalanceOut)
async def update_api_key(
    payload: ApiKeyUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ds: DeepSeekClient = Depends(get_deepseek_client),
):
    key = payload.api_key.strip()
    try:
        data = await ds.get_balance(key)
    except UpstreamHTTPError as exc:
        if exc.status_code in (401, 403):
            raise ApiError(400, "API_KEY_INVALID", "API Key 无效，请检查后重试")
        raise ApiError(502, "UPSTREAM_ERROR", "DeepSeek 服务暂时不可用，请稍后重试")
    except httpx.HTTPError:
        raise ApiError(502, "UPSTREAM_ERROR", "DeepSeek 服务暂时不可用，请稍后重试")

    conflict = db.scalar(select(User).where(User.api_key == key, User.id != user.id))
    if conflict is not None:
        raise ApiError(409, "API_KEY_IN_USE", "该 API Key 已被其他账号绑定")

    user.api_key = key
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "API_KEY_IN_USE", "该 API Key 已被其他账号绑定")

    return BalanceOut(has_api_key=True, valid=True, masked_key=mask_api_key(key), **parse_balance(data))
