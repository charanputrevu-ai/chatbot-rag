from unittest.mock import MagicMock, patch

from app.services.chat_service import (
    build_chat_messages,
    parse_stream_event,
    stream_chat,
)


def test_build_chat_messages_returns_user_prompt():
    prompt = "Hello, world!"

    messages = build_chat_messages(prompt)

    assert messages == [{"role": "user", "content": prompt}]


def test_parse_stream_event_returns_content_when_present():
    event = MagicMock()
    choice = MagicMock()
    choice.delta = {"content": "Hello"}
    event.choices = [choice]

    assert parse_stream_event(event) == "Hello"


def test_parse_stream_event_returns_none_when_empty():
    event = MagicMock()
    event.choices = []

    assert parse_stream_event(event) is None


def test_stream_chat_yields_bytes_from_llm_stream():
    fake_event = MagicMock()
    fake_choice = MagicMock()
    fake_choice.delta = {"content": "Hi"}
    fake_event.choices = [fake_choice]

    fake_stream = iter([fake_event])

    with patch("app.services.chat_service.get_llm_client") as mock_get_client:
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = fake_stream
        mock_get_client.return_value = mock_client

        chunks = list(stream_chat("Hello", "employee@amzur.com"))

    assert chunks == [b"Hi"]

# --- Additional tests for all methods ---
import pytest
from app.services import chat_service

def test__get_user_metadata_keys():
    meta = chat_service._get_user_metadata()
    assert "department" in meta and "environment" in meta and "application" in meta

def test__get_spend_log_metadata():
    meta = {"department": "Dev", "environment": "test", "application": "app"}
    result = chat_service._get_spend_log_metadata("user@amzur.com", meta)
    assert "user@amzur.com" in result

def test__title_fallback_from_prompt():
    assert chat_service._title_fallback_from_prompt("") == "New Chat"
    assert chat_service._title_fallback_from_prompt("The quick brown fox jumps over the lazy dog")

def test__summary_fallback_from_prompt():
    assert chat_service._summary_fallback_from_prompt("") == "General assistant conversation"
    s = chat_service._summary_fallback_from_prompt("This is a long prompt that should be summarized nicely.")
    assert s.startswith("This is a long prompt")

def test__extract_text_content_variants():
    assert chat_service._extract_text_content("  hello world  ") == "hello world"
    assert chat_service._extract_text_content({"text": "  hi  "}) == "hi"
    assert chat_service._extract_text_content(["a", {"text": "b"}]) == "a b"
    assert chat_service._extract_text_content(123) is None

def test__clean_title_candidate():
    assert chat_service._clean_title_candidate("  Title  ") == "Title"

def test__looks_like_raw_prompt():
    assert chat_service._looks_like_raw_prompt("hello world", "hello world")
    assert not chat_service._looks_like_raw_prompt("foo", "bar")

def test_generate_chat_title_fallback(monkeypatch):
    monkeypatch.setattr(chat_service, "_title_fallback_from_prompt", lambda p: "fallback")
    monkeypatch.setattr(chat_service, "get_llm_client", lambda: MagicMock())
    assert chat_service.generate_chat_title("", "user@amzur.com") == "fallback"

def test_generate_chat_summary_fallback(monkeypatch):
    monkeypatch.setattr(chat_service, "_summary_fallback_from_prompt", lambda p: "fallback")
    monkeypatch.setattr(chat_service, "get_llm_client", lambda: MagicMock())
    assert chat_service.generate_chat_summary("", "user@amzur.com") == "fallback"

def test__thread_query():
    from uuid import uuid4
    q = chat_service._thread_query(uuid4())
    assert q is not None

import asyncio
import types

@pytest.mark.asyncio
async def test_list_chat_threads(monkeypatch):
    class FakeScalars:
        def all(self): return []
    class FakeResult:
        def scalars(self): return FakeScalars()
    class FakeDB:
        async def execute(self, q): return FakeResult()
        async def commit(self): pass
    user = types.SimpleNamespace(id=1)
    threads = await chat_service.list_chat_threads(FakeDB(), user)
    assert isinstance(threads, list)

@pytest.mark.asyncio
async def test_create_chat_thread(monkeypatch):
    class FakeThread:
        def __init__(self): self.id = 1
    class FakeDB:
        def add(self, t): pass
        async def commit(self): pass
        async def refresh(self, t): pass
    user = types.SimpleNamespace(id=1, email="user@amzur.com")
    monkeypatch.setattr(chat_service, "generate_chat_title", lambda p, u: "title")
    monkeypatch.setattr(chat_service, "generate_chat_summary", lambda p, u: "summary")
    thread = await chat_service.create_chat_thread(FakeDB(), user, "prompt")
    assert hasattr(thread, "id")

@pytest.mark.asyncio
async def test_get_chat_thread(monkeypatch):
    class FakeResult:
        def scalar_one_or_none(self): return "thread"
    class FakeDB:
        async def execute(self, q): return FakeResult()
    user = types.SimpleNamespace(id=1)
    thread = await chat_service.get_chat_thread(FakeDB(), user, 1)
    assert thread == "thread"

@pytest.mark.asyncio
async def test_delete_chat_thread(monkeypatch):
    async def fake_get(db, user, tid): return "thread"
    monkeypatch.setattr(chat_service, "get_chat_thread", fake_get)
    class FakeDB:
        async def commit(self): pass
        async def delete(self, t): pass
    user = types.SimpleNamespace(id=1)
    result = await chat_service.delete_chat_thread(FakeDB(), user, 1)
    assert result is True

@pytest.mark.asyncio
async def test_stream_chat_for_thread(monkeypatch):
    class FakeScalars:
        def all(self): return []
    class FakeResult:
        def scalars(self): return FakeScalars()
        def scalar_one_or_none(self): return None
    class FakeDB:
        async def execute(self, q): return FakeResult()
        def add(self, obj): pass
        async def commit(self): pass
    class FakeThread:
        id = 1
        title = "New Chat"
        summary = None
        updated_at = None
    monkeypatch.setattr(chat_service, "generate_chat_title", lambda p, u: "title")
    monkeypatch.setattr(chat_service, "generate_chat_summary", lambda p, u: "summary")
    monkeypatch.setattr(chat_service, "get_llm_client", lambda: MagicMock(chat=MagicMock(completions=MagicMock(create=lambda **kwargs: iter([])))))
    async def run():
        gen = chat_service.stream_chat_for_thread(FakeDB(), FakeThread(), "prompt", "user@amzur.com")
        result = [c async for c in gen]
        assert isinstance(result, list)
    await run()
