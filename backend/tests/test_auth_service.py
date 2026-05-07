import pytest
from unittest.mock import MagicMock, patch
from app.services.auth_service import (
    _get_missing_google_settings,
    build_google_auth_url,
    exchange_code_for_tokens,
    fetch_token_info,
    _is_allowed_domain,
    validate_google_user,
    upsert_google_user,
    AuthServiceError
)

import types
import types

# --- _get_missing_google_settings ---
def test_get_missing_google_settings_all_present(monkeypatch):
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_ID', 'id')
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_SECRET', 'secret')
    monkeypatch.setattr('app.core.config.settings.GOOGLE_REDIRECT_URI', 'uri')
    assert _get_missing_google_settings() == []

def test_get_missing_google_settings_missing(monkeypatch):
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_ID', None)
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_SECRET', None)
    monkeypatch.setattr('app.core.config.settings.GOOGLE_REDIRECT_URI', None)
    missing = _get_missing_google_settings()
    assert 'GOOGLE_CLIENT_ID' in missing
    assert 'GOOGLE_CLIENT_SECRET' in missing
    assert 'GOOGLE_REDIRECT_URI' in missing

# --- build_google_auth_url ---
def test_build_google_auth_url_success(monkeypatch):
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_ID', 'id')
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_SECRET', 'secret')
    monkeypatch.setattr('app.core.config.settings.GOOGLE_REDIRECT_URI', 'uri')
    url = build_google_auth_url('state')
    assert 'client_id=id' in url
    assert 'state=state' in url

def test_build_google_auth_url_missing(monkeypatch):
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_ID', None)
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_SECRET', None)
    monkeypatch.setattr('app.core.config.settings.GOOGLE_REDIRECT_URI', None)
    with pytest.raises(AuthServiceError):
        build_google_auth_url('state')

# --- exchange_code_for_tokens ---
@pytest.mark.asyncio
async def test_exchange_code_for_tokens_success(monkeypatch):
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_ID', 'id')
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_SECRET', 'secret')
    monkeypatch.setattr('app.core.config.settings.GOOGLE_REDIRECT_URI', 'uri')
    class FakeResponse:
        status_code = 200
        def json(self):
            return {'access_token': 'token'}
    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc, tb): pass
        async def post(self, url, data): return FakeResponse()
    monkeypatch.setattr('httpx.AsyncClient', lambda timeout: FakeClient())
    result = await exchange_code_for_tokens('code')
    assert result['access_token'] == 'token'

@pytest.mark.asyncio
async def test_exchange_code_for_tokens_fail(monkeypatch):
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_ID', 'id')
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_SECRET', 'secret')
    monkeypatch.setattr('app.core.config.settings.GOOGLE_REDIRECT_URI', 'uri')
    class FakeResponse:
        status_code = 400
        def json(self): return {}
    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc, tb): pass
        async def post(self, url, data): return FakeResponse()
    monkeypatch.setattr('httpx.AsyncClient', lambda timeout: FakeClient())
    with pytest.raises(AuthServiceError):
        await exchange_code_for_tokens('code')

# --- fetch_token_info ---
@pytest.mark.asyncio
async def test_fetch_token_info_success(monkeypatch):
    class FakeResponse:
        status_code = 200
        def json(self): return {'email': 'a@amzur.com'}
    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc, tb): pass
        async def get(self, url, params): return FakeResponse()
    monkeypatch.setattr('httpx.AsyncClient', lambda timeout: FakeClient())
    result = await fetch_token_info('id_token')
    assert result['email'] == 'a@amzur.com'

@pytest.mark.asyncio
async def test_fetch_token_info_fail(monkeypatch):
    class FakeResponse:
        status_code = 400
        def json(self): return {}
    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc, tb): pass
        async def get(self, url, params): return FakeResponse()
    monkeypatch.setattr('httpx.AsyncClient', lambda timeout: FakeClient())
    with pytest.raises(AuthServiceError):
        await fetch_token_info('id_token')

# --- _is_allowed_domain ---
def test_is_allowed_domain_true():
    assert _is_allowed_domain('user@amzur.com')
def test_is_allowed_domain_false():
    assert not _is_allowed_domain('user@other.com')

# --- validate_google_user ---
def test_validate_google_user_success(monkeypatch):
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_ID', 'id')
    info = {
        'email': 'user@amzur.com',
        'email_verified': 'true',
        'sub': 'sub',
        'name': 'User',
        'picture': 'pic',
        'aud': 'id',
        'iss': 'accounts.google.com',
    }
    result = validate_google_user(info)
    assert result['email'] == 'user@amzur.com'
    assert result['google_id'] == 'sub'
    assert result['full_name'] == 'User'
    assert result['picture'] == 'pic'

def test_validate_google_user_fail(monkeypatch):
    monkeypatch.setattr('app.core.config.settings.GOOGLE_CLIENT_ID', 'id')
    info = {'email': '', 'email_verified': 'false', 'sub': '', 'aud': 'id', 'iss': 'bad', 'name': '', 'picture': ''}
    with pytest.raises(AuthServiceError):
        validate_google_user(info)

import asyncio
@pytest.mark.asyncio
async def test_upsert_google_user_new(monkeypatch):
    class FakeUser:
        def __init__(self): self.email = 'user@amzur.com'; self.google_id = 'sub'
    class FakeResult:
        def scalar_one_or_none(self): return None
    class FakeDB:
        async def execute(self, q): return FakeResult()
        def add(self, user): self.user = user
        async def commit(self): pass
        async def refresh(self, user): pass
    profile = {'email': 'user@amzur.com', 'google_id': 'sub', 'full_name': 'User', 'picture': 'pic'}
    monkeypatch.setattr('app.models.user.User', FakeUser)
    db = FakeDB()
    user = await upsert_google_user(db, profile)
    assert user.email == 'user@amzur.com'
    assert user.google_id == 'sub'

@pytest.mark.asyncio
async def test_upsert_google_user_existing(monkeypatch):
    class FakeUser:
        def __init__(self): self.email = 'user@amzur.com'; self.google_id = 'sub'
    class FakeResult:
        def scalar_one_or_none(self): return FakeUser()
    class FakeDB:
        async def execute(self, q): return FakeResult()
        def add(self, user): self.user = user
        async def commit(self): pass
        async def refresh(self, user): pass
    profile = {'email': 'user@amzur.com', 'google_id': 'sub', 'full_name': 'User', 'picture': 'pic'}
    monkeypatch.setattr('app.models.user.User', FakeUser)
    db = FakeDB()
    user = await upsert_google_user(db, profile)
    assert user.email == 'user@amzur.com'
    assert user.google_id == 'sub'
