import asyncio
import sys
from sqlalchemy import text
from app.shared.database import engine

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

async def main():
    async with engine.begin() as conn:
        try:
            await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS full_name VARCHAR(255);"))
            print("Added full_name to users")
        except Exception as e:
            print("full_name error:", e)

        cols = [
            ("started_at", "TIMESTAMP WITH TIME ZONE"),
            ("paused_at", "TIMESTAMP WITH TIME ZONE"),
            ("ended_at", "TIMESTAMP WITH TIME ZONE"),
            ("notes", "TEXT"),
            ("rating", "INTEGER"),
            ("focus_score", "FLOAT")
        ]
        for col_name, col_type in cols:
            try:
                await conn.execute(text(f"ALTER TABLE study_sessions ADD COLUMN IF NOT EXISTS {col_name} {col_type};"))
                print(f"Added column {col_name}")
            except Exception as e:
                print(f"Column {col_name}: {e}")


if __name__ == "__main__":
    asyncio.run(main())
