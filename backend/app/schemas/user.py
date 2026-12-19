"""User profile and API key schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserProfileUpdate(BaseModel):
    """Update current user's profile fields."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=150)


class PasswordChangeRequest(BaseModel):
    """Password rotation payload."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class APIKeyCreateRequest(BaseModel):
    """Create a scoped programmatic API key."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    scopes: list[str] = Field(
        default_factory=lambda: ["monitors:read"], min_length=1, max_length=10
    )


class APIKeyResponse(BaseModel):
    """API key metadata (never exposes secret hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    key_prefix: str
    scopes: list[str]
    last_used_at: datetime | None
    expires_at: datetime | None
    created_at: datetime


class APIKeyCreatedResponse(APIKeyResponse):
    """Returned once upon API key creation with the plaintext secret."""

    secret_key: str
