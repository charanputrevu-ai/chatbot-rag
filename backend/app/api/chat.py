from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.chat import (
    ChatRequest,
    ChatThreadCreateRequest,
    ChatThreadDetailResponse,
    ChatThreadResponse,
    ChatThreadUpdateTitleRequest,
)
from app.services.chat_service import (
    create_chat_thread,
    delete_chat_thread,
    get_chat_thread,
    list_chat_threads,
    stream_chat,
    stream_chat_for_thread,
    update_chat_thread_title,
)

router = APIRouter()


@router.post("/chat")
async def chat(request: ChatRequest, current_user: User = Depends(get_current_user)):
    try:
        return StreamingResponse(
            stream_chat(request.prompt, current_user.email),
            media_type="text/plain",
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "llm_error", "message": str(exc)},
        )


@router.get("/chat/sessions", response_model=list[ChatThreadResponse])
async def get_chat_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ChatThreadResponse]:
    threads = await list_chat_threads(db, current_user)
    return [ChatThreadResponse.model_validate(item) for item in threads]


@router.post("/chat/sessions", response_model=ChatThreadResponse)
async def create_chat_session(
    request: ChatThreadCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatThreadResponse:
    thread = await create_chat_thread(db, current_user, request.initial_prompt)
    return ChatThreadResponse.model_validate(thread)


@router.get("/chat/sessions/{thread_id}", response_model=ChatThreadDetailResponse)
async def get_chat_session_detail(
    thread_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatThreadDetailResponse:
    thread = await get_chat_thread(db, current_user, thread_id)
    if thread is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": "Chat session not found"},
        )
    return ChatThreadDetailResponse.model_validate(thread)


@router.delete("/chat/sessions/{thread_id}")
async def remove_chat_session(
    thread_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, bool]:
    deleted = await delete_chat_thread(db, current_user, thread_id)
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": "Chat session not found"},
        )
    return {"deleted": True}


@router.put("/chat/sessions/{thread_id}/title", response_model=ChatThreadResponse)
async def update_chat_session_title(
    thread_id: UUID,
    request: ChatThreadUpdateTitleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatThreadResponse:
    thread = await update_chat_thread_title(db, current_user, thread_id, request.title)
    if thread is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": "Chat session not found"},
        )
    return ChatThreadResponse.model_validate(thread)


@router.post("/chat/sessions/{thread_id}/messages")
async def send_chat_message(
    thread_id: UUID,
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    thread = await get_chat_thread(db, current_user, thread_id)
    if thread is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": "Chat session not found"},
        )

    try:
        return StreamingResponse(
            stream_chat_for_thread(db, thread, request.prompt, current_user.email),
            media_type="text/plain",
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "llm_error", "message": str(exc)},
        )
