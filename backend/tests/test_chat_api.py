import asyncio
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.main import app
from app.models.user import User


def test_chat_endpoint_streams_text_response():
    """Test that chat endpoint streams response from LLM."""

    def fake_current_user() -> User:
        return User(
            id=uuid.uuid4(),
            email="employee@amzur.com",
            google_id="google-123",
            full_name="Amzur Employee",
            picture=None,
        )

    def fake_stream_generator():
        yield b"Hello "
        yield b"world!"

    app.dependency_overrides[get_current_user] = fake_current_user
    with patch("app.api.chat.stream_chat", return_value=fake_stream_generator()):
        client = TestClient(app)
        response = client.post("/api/chat", json={"prompt": "Hello"})
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.text == "Hello world!"
