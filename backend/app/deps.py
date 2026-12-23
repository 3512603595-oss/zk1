from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .errors import ApiError
from .models import User
from .security import decode_access_token
from .services.deepseek import DeepSeekClient

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise ApiError(401, "UNAUTHORIZED", "请先登录")
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise ApiError(401, "UNAUTHORIZED", "登录已过期，请重新登录")
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(401, "UNAUTHORIZED", "账号不存在，请重新登录")
    return user


def get_deepseek_client() -> DeepSeekClient:
    return DeepSeekClient(get_settings().deepseek_base_url)
