from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.shared.config import get_settings

settings = get_settings()

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_async_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    echo=False,
    connect_args=connect_args,
)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


from sqlalchemy import text


async def create_tables():
    """Create all tables and perform simple column migrations safely."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Simple migrations using IF NOT EXISTS or individual transactions
    if settings.DATABASE_URL.startswith("postgresql"):
        async with engine.begin() as conn:
            await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS full_name VARCHAR(255);"))
            await conn.execute(text("ALTER TABLE resources ADD COLUMN IF NOT EXISTS chunk_count INTEGER NOT NULL DEFAULT 0;"))
            columns_to_add = [
                ("started_at", "TIMESTAMP WITH TIME ZONE"),
                ("paused_at", "TIMESTAMP WITH TIME ZONE"),
                ("ended_at", "TIMESTAMP WITH TIME ZONE"),
                ("notes", "TEXT"),
                ("rating", "INTEGER"),
                ("focus_score", "FLOAT")
            ]
            for col_name, col_type in columns_to_add:
                await conn.execute(text(f"ALTER TABLE study_sessions ADD COLUMN IF NOT EXISTS {col_name} {col_type};"))
    else:
        # SQLite
        try:
            async with engine.begin() as conn:
                await conn.execute(text("ALTER TABLE resources ADD COLUMN chunk_count INTEGER NOT NULL DEFAULT 0;"))
        except Exception:
            pass
        columns_to_add = [
            ("started_at", "TIMESTAMP WITH TIME ZONE"),
            ("paused_at", "TIMESTAMP WITH TIME ZONE"),
            ("ended_at", "TIMESTAMP WITH TIME ZONE"),
            ("notes", "TEXT"),
            ("rating", "INTEGER"),
            ("focus_score", "FLOAT")
        ]
        for col_name, col_type in columns_to_add:
            try:
                async with engine.begin() as conn:
                    await conn.execute(text(f"ALTER TABLE study_sessions ADD COLUMN {col_name} {col_type};"))
            except Exception:
                pass



