"""Private beta authentication routes."""

from typing import Any

from fastapi import APIRouter, HTTPException, Depends

from backend.auth.dependencies import is_beta_auth_enabled, require_beta_user
from backend.auth.models import BetaStatusResponse, LoginRequest, LoginResponse, RegisterRequest
from backend.auth.security import create_access_token
from backend.auth.supabase_users import (
    AppUserAccessError,
    AppUserAlreadyExistsError,
    AppUserAuthError,
    AppUserRegistrationError,
    authenticate_app_user,
    create_app_user,
)
from backend.db.supabase_client import SupabaseConfigError

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/beta-status", response_model=BetaStatusResponse)
def beta_status() -> BetaStatusResponse:
    """Return private beta auth mode."""
    enabled = is_beta_auth_enabled()
    return BetaStatusResponse(enabled=enabled, mode="private_beta" if enabled else "local_development")



@router.post("/register", response_model=LoginResponse)
def register(request: RegisterRequest) -> LoginResponse:
    """Register a new app user against Supabase app_users."""
    try:
        safe_user = create_app_user(
            username=request.username,
            email=request.email,
            password=request.password,
            display_name=request.display_name,
        )
    except AppUserAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except AppUserRegistrationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SupabaseConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return LoginResponse(access_token=create_access_token(safe_user), user=safe_user)


@router.post("/login", response_model=LoginResponse)
def login(request: LoginRequest) -> LoginResponse:
    """Authenticate a private beta user against Supabase app_users."""
    try:
        safe_user = authenticate_app_user(request.username, request.password)
    except AppUserAuthError:
        raise HTTPException(status_code=401, detail="Usuario o contrasena incorrectos.")
    except AppUserAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SupabaseConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return LoginResponse(access_token=create_access_token(safe_user), user=safe_user)


@router.get("/me")
def me(user: dict[str, Any] = Depends(require_beta_user)) -> dict[str, Any]:
    """Return authenticated beta user."""
    return user


@router.post("/logout")
def logout() -> dict[str, str]:
    """Client-side logout acknowledgement."""
    return {"status": "ok"}
