"""Pydantic models for private beta auth."""

from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    display_name: str | None = None


class PasswordResetRequest(BaseModel):
    identifier: str


class PasswordResetRequestResponse(BaseModel):
    message: str
    expires_minutes: int
    debug_reset_token: str | None = None


class PasswordResetConfirmRequest(BaseModel):
    token: str
    new_password: str


class BetaUserPublic(BaseModel):
    user_id: str | None = None
    username: str
    email: str | None = None
    display_name: str
    role: str
    plan: str = "premium"
    plan_status: str = "active"
    access_expires_at: str | None = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: BetaUserPublic


class PasswordResetConfirmResponse(BaseModel):
    message: str
    user: BetaUserPublic


class BetaStatusResponse(BaseModel):
    enabled: bool
    mode: str
