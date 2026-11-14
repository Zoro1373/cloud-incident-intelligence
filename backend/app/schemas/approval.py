"""Approval wire schemas."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field


class ApprovalDecision(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    PENDING = "PENDING"


class ApprovalDecisionRequest(BaseModel):
    decision: ApprovalDecision = Field(..., description="Approval decision: APPROVED or REJECTED")
    comment: str = Field(default="", description="Approver rationale or rejection notes")
    parameters_hash: str = Field(..., description="Cryptographic SHA-256 hash of action parameters for verification")
    confirm_resource_name: Optional[str] = Field(
        default=None,
        description="Explicit typed resource name confirmation required for Level 3 high-risk actions",
    )


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    action_id: str
    requested_at: datetime
    approver_user: Optional[str] = None
    decision: Optional[str] = "PENDING"
    decided_at: Optional[datetime] = None
    comment: Optional[str] = None
    parameters_hash: str
    expires_at: Optional[datetime] = None
    additional_confirmation: Optional[Dict[str, Any]] = None

