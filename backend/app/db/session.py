from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    pass


_engine = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def _get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _engine, _session_factory

    if _session_factory is not None:
        return _session_factory

    if not settings.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured")

    _engine = create_async_engine(settings.DATABASE_URL, future=True)
    _session_factory = async_sessionmaker(
        bind=_engine,
        autoflush=False,
        expire_on_commit=False,
    )
    return _session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    session_factory = _get_session_factory()
    async with session_factory() as session:
        yield session


async def init_db() -> None:
    global _engine

    if not settings.DATABASE_URL:
        return

    _get_session_factory()
    if _engine is None:
        raise RuntimeError("Database engine is not initialized")

    # Import models before create_all so metadata is populated.
    from app.models.chat_message import ChatMessage  # noqa: F401
    from app.models.chat_thread import ChatThread  # noqa: F401
    from app.models.user import User  # noqa: F401

    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
