"""Security, JWT Authentication, and Role-Based Access Control (RBAC)."""

from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Callable, List, Optional, Set
import jwt
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from backend.app.core.config import settings

# HTTP Bearer scheme (auto_error=False so we can provide our standard 401 error payload)
bearer_scheme = HTTPBearer(auto_error=False)
ALGORITHM = "HS256"


class UserRole(str, Enum):
    VIEWER = "viewer"
    ENGINEER = "engineer"
    SECURITY_APPROVER = "security_approver"
    ADMIN = "admin"
    SYSTEM = "system"


class AuthenticatedUser(BaseModel):
    username: str
    role: UserRole
    extra: Optional[dict] = Field(default_factory=dict)


def create_access_token(
    username: str,
    role: UserRole,
    expires_minutes: int = 60,
    extra_claims: Optional[dict] = None,
) -> str:
    """Create a signed JWT access token with role and expiry."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=expires_minutes)

    payload = {
        "sub": username,
        "role": role.value if isinstance(role, UserRole) else str(role),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)

    secret = settings.JWT_SECRET.get_secret_value()
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> AuthenticatedUser:
    """Decode and validate a JWT access token."""
    secret = settings.JWT_SECRET.get_secret_value()
    try:
        payload = jwt.decode(token, secret, algorithms=[ALGORITHM])
        username = payload.get("sub")
        role_str = payload.get("role")
        if not username or not role_str:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token payload missing required claims ('sub', 'role')",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            role = UserRole(role_str)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid role claim in token: '{role_str}'",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return AuthenticatedUser(username=username, role=role, extra=payload)

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(exc)}",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(bearer_scheme),
) -> AuthenticatedUser:
    """FastAPI dependency to extract and validate the current authenticated user."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return decode_access_token(credentials.credentials)


def require_roles(*allowed_roles: UserRole) -> Callable:
    """FastAPI dependency factory enforcing that current user has one of the allowed roles."""
    allowed_set: Set[UserRole] = set(allowed_roles)

    async def role_checker(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if current_user.role not in allowed_set:
            allowed_names = [r.value for r in allowed_roles]
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role.value}' is not authorized. Allowed roles: {allowed_names}",
            )
        return current_user

    return role_checker

