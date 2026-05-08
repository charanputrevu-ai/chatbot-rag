from typing import Any, Optional
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.models.user import User

GOOGLE_AUTH_BASE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_TOKEN_INFO_URL = "https://oauth2.googleapis.com/tokeninfo"
ALLOWED_ORG_DOMAIN = "amzur.com"


class AuthServiceError(Exception):
    pass


def _get_missing_google_settings() -> list[str]:
    missing: list[str] = []
    if not settings.GOOGLE_CLIENT_ID:
        missing.append("GOOGLE_CLIENT_ID")
    if not settings.GOOGLE_CLIENT_SECRET:
        missing.append("GOOGLE_CLIENT_SECRET")
    if not settings.GOOGLE_REDIRECT_URI:
        missing.append("GOOGLE_REDIRECT_URI")
    return missing


def _is_allowed_domain(email: str) -> bool:
    return email.lower().endswith(f"@{ALLOWED_ORG_DOMAIN}")


def build_google_auth_url(state: str) -> str:
    missing = _get_missing_google_settings()
    if missing:
        raise AuthServiceError(f"Google OAuth client settings are incomplete: {', '.join(missing)}")

    query = urlencode(
        {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "access_type": "offline",
            "prompt": "select_account",
            "hd": ALLOWED_ORG_DOMAIN,
        }
    )
    return f"{GOOGLE_AUTH_BASE_URL}?{query}"


async def exchange_code_for_tokens(code: str) -> dict[str, Any]:
    missing = _get_missing_google_settings()
    if missing:
        raise AuthServiceError(f"Google OAuth client settings are incomplete: {', '.join(missing)}")

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )

    if response.status_code != 200:
        raise AuthServiceError("Failed to exchange Google authorization code")

    return response.json()


async def fetch_token_info(id_token: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(GOOGLE_TOKEN_INFO_URL, params={"id_token": id_token})

    if response.status_code != 200:
        raise AuthServiceError("Failed to validate Google ID token")

    return response.json()


def validate_google_user(token_info: dict[str, Any]) -> dict[str, str]:
    if not settings.GOOGLE_CLIENT_ID:
        raise AuthServiceError("Google OAuth client settings are incomplete: GOOGLE_CLIENT_ID")

    email = token_info.get("email")
    email_verified = token_info.get("email_verified")
    google_sub = token_info.get("sub")
    full_name = token_info.get("name")
    picture = token_info.get("picture")
    audience = token_info.get("aud")
    issuer = token_info.get("iss")

    if not isinstance(email, str) or not email:
        raise AuthServiceError("Google user email is missing")
    if email_verified not in ("true", True):
        raise AuthServiceError("Google account email is not verified")
    if audience != settings.GOOGLE_CLIENT_ID:
        raise AuthServiceError("Google token audience mismatch")
    if issuer not in ("accounts.google.com", "https://accounts.google.com"):
        raise AuthServiceError("Google token issuer is invalid")
    if not _is_allowed_domain(email):
        raise AuthServiceError("Only amzur.com employees can sign in")
    if not isinstance(google_sub, str) or not google_sub:
        raise AuthServiceError("Google subject identifier is missing")

    return {
        "email": email,
        "google_id": google_sub,
        "full_name": full_name or "",
        "picture": picture or "",
    }


async def upsert_google_user(db: AsyncSession, profile: dict[str, str]) -> User:
    email = profile["email"]
    google_id = profile["google_id"]

    result = await db.execute(select(User).where(User.email == email))
    user: Optional[User] = result.scalar_one_or_none()

    if user is None:
        user = User(
            email=email,
            google_id=google_id,
            full_name=profile.get("full_name") or None,
            picture=profile.get("picture") or None,
        )
        db.add(user)
    else:
        user.google_id = google_id
        user.full_name = profile.get("full_name") or user.full_name
        user.picture = profile.get("picture") or user.picture

    await db.commit()
    await db.refresh(user)
    return user


async def signup_user(db: AsyncSession, email: str, password: str, full_name: str) -> User:
    """Register a new user with email and password."""
    if not _is_allowed_domain(email):
        raise AuthServiceError("Only amzur.com employees can sign up")

    # Check if user already exists
    result = await db.execute(select(User).where(User.email == email))
    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise AuthServiceError("User with this email already exists")

    # Create new user with hashed password
    hashed_pwd = hash_password(password)
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hashed_pwd,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User:
    """Authenticate user with email and password."""
    result = await db.execute(select(User).where(User.email == email))
    user: Optional[User] = result.scalar_one_or_none()

    if not user or not user.hashed_password:
        raise AuthServiceError("Invalid email or password")

    if not verify_password(password, user.hashed_password):
        raise AuthServiceError("Invalid email or password")

    return user
