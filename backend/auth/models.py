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


class BetaStatusResponse(BaseModel):
    enabled: bool
    mode: str