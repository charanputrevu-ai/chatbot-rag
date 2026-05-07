import json
from typing import Optional

import httpx
from openai import OpenAI

from app.core.config import settings


def get_llm_client() -> OpenAI:
    api_key = settings.LITELLM_VIRTUAL_KEY or settings.LITELLM_API_KEY
    if not api_key:
        raise RuntimeError("LiteLLM API key is not configured")
    if not settings.LITELLM_PROXY_URL:
        raise RuntimeError("LiteLLM proxy URL is not configured")

    # Create httpx client with proper SSL handling and headers (like in test file)
    http_client = httpx.Client(
        verify=True,  # Verify SSL certificates
        timeout=60.0,  # Set reasonable timeout
        headers={
            "User-Agent": "curl/8.5.0"  # Match curl's user agent to bypass potential nginx filtering
        }
    )

    return OpenAI(
        api_key=api_key,
        base_url=settings.LITELLM_PROXY_URL,
        http_client=http_client
    )