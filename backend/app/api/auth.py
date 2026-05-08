import secrets

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, LogoutResponse, SignupRequest, UserResponse
from app.services.auth_service import (
    AuthServiceError,
    authenticate_user,
    build_google_auth_url,
    exchange_code_for_tokens,
    fetch_token_info,
    signup_user,
    upsert_google_user,
    validate_google_user,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _is_secure_cookie() -> bool:
    return settings.ENVIRONMENT.lower() != "development"


@router.post("/signup", response_model=UserResponse)
async def signup(
    signup_data: SignupRequest,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    try:
        user = await signup_user(db, signup_data.email, signup_data.password, signup_data.name)
    except AuthServiceError as exc:
        raise HTTPException(
            status_code=400,
            detail={"error": "signup_error", "message": str(exc)},
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": "signup_error", "message": str(exc)},
        ) from exc

    access_token = create_access_token(user_id=str(user.id), email=user.email)

    response = JSONResponse(UserResponse.model_validate(user).model_dump(mode="json"))
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=_is_secure_cookie(),
        samesite="lax",
        max_age=settings.JWT_EXPIRE_MINUTES * 60,
        path="/",
    )
    return response


@router.post("/login", response_model=UserResponse)
async def login(
    login_data: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    try:
        user = await authenticate_user(db, login_data.email, login_data.password)
    except AuthServiceError as exc:
        raise HTTPException(
            status_code=401,
            detail={"error": "auth_error", "message": str(exc)},
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": "auth_error", "message": str(exc)},
        ) from exc

    access_token = create_access_token(user_id=str(user.id), email=user.email)

    response = JSONResponse(UserResponse.model_validate(user).model_dump(mode="json"))
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=_is_secure_cookie(),
        samesite="lax",
        max_age=settings.JWT_EXPIRE_MINUTES * 60,
        path="/",
    )
    return response


@router.get("/google/login")
async def google_login() -> RedirectResponse:
    state = secrets.token_urlsafe(32)
    try:
        auth_url = build_google_auth_url(state)
    except AuthServiceError as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": "oauth_config_error", "message": str(exc)},
        ) from exc

    response = RedirectResponse(url=auth_url, status_code=302)
    response.set_cookie(
        key="oauth_state",
        value=state,
        httponly=True,
        secure=_is_secure_cookie(),
        samesite="lax",
        max_age=600,
        path="/",
    )
    return response


@router.get("/google/callback")
async def google_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    oauth_state: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    if not code or not state:
        raise HTTPException(
            status_code=400,
            detail={"error": "oauth_error", "message": "Missing OAuth callback parameters"},
        )

    if not oauth_state or oauth_state != state:
        raise HTTPException(
            status_code=400,
            detail={"error": "oauth_error", "message": "Invalid OAuth state"},
        )

    try:
        token_data = await exchange_code_for_tokens(code)
        id_token = token_data.get("id_token")
        if not isinstance(id_token, str) or not id_token:
            raise AuthServiceError("Google ID token is missing in callback response")

        token_info = await fetch_token_info(id_token)
        profile = validate_google_user(token_info)
        user = await upsert_google_user(db, profile)
        access_token = create_access_token(user_id=str(user.id), email=user.email)
    except AuthServiceError as exc:
        raise HTTPException(
            status_code=401,
            detail={"error": "oauth_error", "message": str(exc)},
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": "oauth_error", "message": str(exc)},
        ) from exc

    frontend_url = settings.FRONTEND_URL or "http://localhost:5173"
    response = RedirectResponse(url=frontend_url, status_code=302)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=_is_secure_cookie(),
        samesite="lax",
        max_age=settings.JWT_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.delete_cookie(key="oauth_state", path="/")
    return response


@router.get("/me", response_model=UserResponse)
async def read_current_user(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post("/logout", response_model=LogoutResponse)
async def logout() -> JSONResponse:
    response = JSONResponse({"message": "Logged out successfully"})
    response.delete_cookie(key="access_token", path="/")
    return response
