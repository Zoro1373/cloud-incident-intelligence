"""Interactive Role-Scoped JWT Token Issuer for Dashboard & Demo Environments."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.core.config import settings
from backend.app.core.security import UserRole, create_access_token

router = APIRouter(prefix="/auth", tags=["Authentication"])


class TokenRequest(BaseModel):
    """Request payload for issuing a role-scoped JWT in dev/staging/test environments."""

    username: str = Field(..., min_length=1, max_length=128, description="Operator or demo principal name")
    role: UserRole = Field(..., description="Requested RBAC role (viewer, engineer, security_approver, admin)")


class TokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"
    username: str
    role: str


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Issue a role-scoped JWT for interactive dashboard RBAC switching",
)
async def issue_role_token(payload: TokenRequest) -> TokenResponse:
    """Issue a signed JWT for the requested role in non-production environments."""
    if settings.ENVIRONMENT.lower() not in ("dev", "staging", "test"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Interactive token issuance is disabled in production environments.",
        )

    token = create_access_token(username=payload.username, role=payload.role)
    role_str = payload.role.value if isinstance(payload.role, UserRole) else str(payload.role)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        username=payload.username,
        role=role_str,
    )
