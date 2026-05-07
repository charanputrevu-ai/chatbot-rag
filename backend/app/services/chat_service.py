from datetime import UTC, datetime
from typing import Any, AsyncGenerator, Generator
from uuid import UUID

import json
from openai import OpenAIError
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.llm import get_llm_client
from app.core.config import settings
from app.models.chat_message import ChatMessage
from app.models.chat_thread import ChatThread
from app.models.user import User


def build_chat_messages(prompt: str, history: list[ChatMessage] | None = None) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    if history:
        for item in history:
            if item.role in {"user", "assistant"}:
                messages.append({"role": item.role, "content": item.content})

    if not messages or messages[-1]["content"] != prompt:
        messages.append({"role": "user", "content": prompt})
    return messages


def _get_user_metadata() -> dict[str, str]:
    return {
        "department": settings.LITELLM_DEPARTMENT or "Development",
        "environment": settings.LITELLM_ENVIRONMENT or "testing",
        "application": settings.APP_NAME,
    }


def _get_spend_log_metadata(user_email: str, user_metadata: dict[str, str]) -> str:
    return json.dumps(
        {
            "end_user": user_email,
            "department": user_metadata["department"],
            "environment": user_metadata["environment"],
        }
    )


def _title_fallback_from_prompt(prompt: str) -> str:
    cleaned = " ".join(prompt.strip().split())
    if not cleaned:
        return "New Chat"

    # Prefer keyword extraction so fallback is still a short summary and not the full prompt.
    stopwords = {
        "a", "an", "the", "and", "or", "but", "if", "then", "else", "to", "for", "of", "on",
        "in", "at", "with", "from", "by", "about", "as", "is", "are", "was", "were", "be",
        "can", "could", "should", "would", "will", "i", "you", "we", "they", "it", "this",
        "that", "these", "those", "my", "your", "our", "their", "me", "us", "please", "help",
    }
    words = [w.strip(".,:;!?()[]{}\"'`-").lower() for w in cleaned.split(" ")]
    keywords = [w for w in words if w and w not in stopwords and len(w) > 2]
    selected = (keywords[:6] if keywords else words[:4])
    title = " ".join(selected).title().strip()
    return (title or "New Chat")[:80]


def _summary_fallback_from_prompt(prompt: str) -> str:
    cleaned = " ".join(prompt.strip().split())
    if not cleaned:
        return "General assistant conversation"
    words = cleaned.split(" ")
    summary = " ".join(words[:18])
    return summary[:160]


def _extract_text_content(content: Any) -> str | None:
    if isinstance(content, str):
        cleaned = " ".join(content.strip().split())
        return cleaned or None

    if isinstance(content, dict):
        text = content.get("text")
        if isinstance(text, str):
            cleaned = " ".join(text.strip().split())
            return cleaned or None

    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    parts.append(text)

        joined = " ".join(" ".join(parts).strip().split())
        return joined or None

    return None


def _clean_title_candidate(value: str) -> str:
    cleaned = " ".join(value.strip().split())
    cleaned = cleaned.strip("\"'` ")
    return cleaned[:80]


def _looks_like_raw_prompt(title: str, prompt: str) -> bool:
    normalized_title = " ".join(title.lower().split())
    normalized_prompt = " ".join(prompt.lower().split())
    if not normalized_title or not normalized_prompt:
        return False
    if normalized_title == normalized_prompt:
        return True
    # Treat near-identical variants as raw prompt reuse.
    if normalized_prompt in normalized_title or normalized_title in normalized_prompt:
        return True
    # If the title is just the beginning of the prompt, prefer fallback summary title.
    return normalized_prompt.startswith(normalized_title) and len(normalized_title.split()) >= 5


def generate_chat_title(prompt: str, user_email: str) -> str:
    fallback = _title_fallback_from_prompt(prompt)
    if not prompt.strip():
        return fallback

    client = get_llm_client()
    user_metadata = _get_user_metadata()
    spend_logs_metadata = _get_spend_log_metadata(user_email, user_metadata)
    try:
        completion = client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "Generate a concise chat title in under 8 words. Return only the title.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=24,
            user=user_email,
            extra_body={"metadata": user_metadata},
            extra_headers={"x-litellm-spend-logs-metadata": spend_logs_metadata},
            stream=False,
        )
        text = completion.choices[0].message.content if completion.choices else None
        parsed = _extract_text_content(text)
        if parsed:
            title = _clean_title_candidate(parsed)
            if title and not _looks_like_raw_prompt(title, prompt):
                return title
    except Exception:
        return fallback
    return fallback


def generate_chat_summary(prompt: str, user_email: str) -> str:
    fallback = _summary_fallback_from_prompt(prompt)
    if not prompt.strip():
        return fallback

    client = get_llm_client()
    user_metadata = _get_user_metadata()
    spend_logs_metadata = _get_spend_log_metadata(user_email, user_metadata)
    try:
        completion = client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "Summarize this chat topic in one concise sentence under 18 words. Return only the summary.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=40,
            user=user_email,
            extra_body={"metadata": user_metadata},
            extra_headers={"x-litellm-spend-logs-metadata": spend_logs_metadata},
            stream=False,
        )
        text = completion.choices[0].message.content if completion.choices else None
        parsed = _extract_text_content(text)
        if parsed:
            return parsed[:160]
    except Exception:
        return fallback
    return fallback


def parse_stream_event(event: Any) -> str | None:
    for choice in getattr(event, "choices", []):
        delta = getattr(choice, "delta", None)
        if isinstance(delta, dict):
            content = delta.get("content")
        else:
            content = getattr(delta, "content", None) if delta is not None else None

        if isinstance(content, str) and content:
            return content

        if isinstance(content, dict):
            text = content.get("text")
            if isinstance(text, str) and text:
                return text

        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict):
                    text = item.get("text")
                    if isinstance(text, str) and text:
                        parts.append(text)

            joined = "".join(parts)
            if joined:
                return joined

    return None


def stream_chat(prompt: str, user_email: str) -> Generator[bytes, None, None]:
    client = get_llm_client()
    user_metadata = _get_user_metadata()
    spend_logs_metadata = _get_spend_log_metadata(user_email, user_metadata)
    
    try:
        stream = client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=build_chat_messages(prompt),
            temperature=0.2,
            max_tokens=settings.LLM_MAX_TOKENS,
            user=user_email,
            extra_body={"metadata": user_metadata},
            extra_headers={"x-litellm-spend-logs-metadata": spend_logs_metadata},
            stream=True,
        )

        for event in stream:
            content = parse_stream_event(event)
            if content:
                yield content.encode("utf-8")
    except OpenAIError as exc:
        error_payload = json.dumps({"error": "llm_error", "message": str(exc)})
        yield f"\n{error_payload}".encode("utf-8")
    except Exception as exc:
        error_payload = json.dumps({"error": "llm_error", "message": str(exc)})
        yield f"\n{error_payload}".encode("utf-8")


def _thread_query(user_id: UUID) -> Select[tuple[ChatThread]]:
    return (
        select(ChatThread)
        .where(ChatThread.user_id == user_id)
        .order_by(ChatThread.updated_at.desc(), ChatThread.created_at.desc())
    )


async def list_chat_threads(db: AsyncSession, user: User) -> list[ChatThread]:
    result = await db.execute(_thread_query(user.id))
    threads = list(result.scalars().all())

    updated = False
    for thread in threads:
        first_user_result = await db.execute(
            select(ChatMessage)
            .where(ChatMessage.thread_id == thread.id, ChatMessage.role == "user")
            .order_by(ChatMessage.created_at.asc())
            .limit(1)
        )
        first_user_message = first_user_result.scalar_one_or_none()
        if first_user_message is None:
            continue

        base_prompt = first_user_message.content
        if _looks_like_raw_prompt(thread.title, base_prompt):
            thread.title = _title_fallback_from_prompt(base_prompt)
            updated = True

        if not thread.summary or _looks_like_raw_prompt(thread.summary, base_prompt):
            thread.summary = _summary_fallback_from_prompt(base_prompt)
            updated = True

    if updated:
        await db.commit()

    return threads


async def create_chat_thread(db: AsyncSession, user: User, initial_prompt: str | None = None) -> ChatThread:
    title = generate_chat_title(initial_prompt, user.email) if initial_prompt else "New Chat"
    summary = generate_chat_summary(initial_prompt, user.email) if initial_prompt else None
    thread = ChatThread(user_id=user.id, title=title, summary=summary)
    db.add(thread)
    await db.commit()
    await db.refresh(thread)
    return thread


async def get_chat_thread(db: AsyncSession, user: User, thread_id: UUID) -> ChatThread | None:
    result = await db.execute(
        select(ChatThread)
        .options(selectinload(ChatThread.messages))
        .where(ChatThread.id == thread_id, ChatThread.user_id == user.id)
    )
    return result.scalar_one_or_none()


async def delete_chat_thread(db: AsyncSession, user: User, thread_id: UUID) -> bool:
    thread = await get_chat_thread(db, user, thread_id)
    if thread is None:
        return False
    await db.delete(thread)
    await db.commit()
    return True


async def update_chat_thread_title(db: AsyncSession, user: User, thread_id: UUID, new_title: str) -> ChatThread | None:
    thread = await get_chat_thread(db, user, thread_id)
    if thread is None:
        return None
    thread.title = new_title
    thread.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(thread)
    return thread


async def stream_chat_for_thread(
    db: AsyncSession,
    thread: ChatThread,
    prompt: str,
    user_email: str,
) -> AsyncGenerator[bytes, None]:
    cleaned_prompt = prompt.strip()
    if not cleaned_prompt:
        yield b""
        return

    # If this is the first user prompt in an empty thread, generate metadata immediately.
    first_message_check = await db.execute(
        select(ChatMessage.id).where(ChatMessage.thread_id == thread.id).limit(1)
    )
    is_first_message = first_message_check.scalar_one_or_none() is None
    if is_first_message:
        if thread.title == "New Chat" or _looks_like_raw_prompt(thread.title, cleaned_prompt):
            thread.title = generate_chat_title(cleaned_prompt, user_email)
        if not thread.summary or _looks_like_raw_prompt(thread.summary, cleaned_prompt):
            thread.summary = generate_chat_summary(cleaned_prompt, user_email)

    user_message = ChatMessage(thread_id=thread.id, role="user", content=cleaned_prompt)
    db.add(user_message)
    thread.updated_at = datetime.now(UTC)
    await db.commit()

    # Reload ordered message history, including the newly stored user prompt.
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.thread_id == thread.id)
        .order_by(ChatMessage.created_at.asc())
    )
    history = list(result.scalars().all())

    user_metadata = _get_user_metadata()
    spend_logs_metadata = _get_spend_log_metadata(user_email, user_metadata)
    client = get_llm_client()
    chunks: list[str] = []
    try:
        stream = client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=build_chat_messages(cleaned_prompt, history),
            temperature=0.2,
            max_tokens=settings.LLM_MAX_TOKENS,
            user=user_email,
            extra_body={"metadata": user_metadata},
            extra_headers={"x-litellm-spend-logs-metadata": spend_logs_metadata},
            stream=True,
        )

        for event in stream:
            content = parse_stream_event(event)
            if content:
                chunks.append(content)
                yield content.encode("utf-8")

        assistant_content = "".join(chunks).strip() or "I could not generate a response."
        db.add(ChatMessage(thread_id=thread.id, role="assistant", content=assistant_content))
        thread.updated_at = datetime.now(UTC)
        await db.commit()
    except OpenAIError as exc:
        error_payload = json.dumps({"error": "llm_error", "message": str(exc)})
        yield f"\n{error_payload}".encode("utf-8")
    except Exception as exc:
        error_payload = json.dumps({"error": "llm_error", "message": str(exc)})
        yield f"\n{error_payload}".encode("utf-8")
