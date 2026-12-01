import hmac
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings


_bearer_scheme = HTTPBearer(auto_error=False)


def verify_admin_credentials(username: str, password: str, settings: Settings) -> bool:
    """Constant-time check of admin username and password."""
    user_ok = hmac.compare_digest(username.strip(), settings.ADMIN_USERNAME)
    pass_ok = hmac.compare_digest(password, settings.ADMIN_PASSWORD)
    return user_ok and pass_ok


def create_admin_token(username: str, settings: Settings) -> str:
    """Create signed JWT for authenticated admin sessions."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "role": "admin",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.JWT_EXPIRE_HOURS)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_admin_token(token: str, settings: Settings) -> str:
    """Decode and validate admin JWT token, returning username."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        if payload.get("role") != "admin" or not payload.get("sub"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的管理员凭证",
            )
        return str(payload["sub"])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录已过期，请重新登录",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="管理员身份校验失败",
        ) from exc


def require_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> str:
    """FastAPI dependency enforcing Bearer token authentication for admin endpoints."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="请先登录管理后台",
        )
    return decode_admin_token(credentials.credentials, settings)


def require_admin_flexible(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    token: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> str:
    """Allow Bearer header or query token (useful for direct <img> screenshot display)."""
    raw_token = credentials.credentials if credentials and credentials.scheme.lower() == "bearer" else token
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="请先登录管理后台",
        )
    return decode_admin_token(raw_token, settings)
