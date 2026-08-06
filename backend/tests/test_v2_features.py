import pytest
import asyncio
import uuid
from httpx import AsyncClient, ASGITransport
from main import app
from app.auth.security import create_access_token
from app.auth.models import User
from tests.conftest import setup_test_db, teardown_test_db
from app.shared.dependencies import get_db


def test_dashboard_endpoint():
    async def run():
        engine, Session = await setup_test_db()
        async with Session() as db_session:
            async def _get_db_override():
                yield db_session

            app.dependency_overrides[get_db] = _get_db_override

            uid = str(uuid.uuid4())[:8]
            user = User(email=f"user_{uid}@example.com", password_hash="hashed_pw", full_name="Shanks Test")
            db_session.add(user)
            await db_session.commit()
            await db_session.refresh(user)

            from app.shared.config import get_settings
            settings = get_settings()
            token = create_access_token({"sub": str(user.id)}, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
            headers = {"Authorization": f"Bearer {token}"}

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                res = await ac.get("/api/dashboard", headers=headers)
                assert res.status_code == 200
                data = res.json()
                assert "greeting" in data
                assert "today_goal" in data
                assert "gamification" in data

            app.dependency_overrides.clear()
        await teardown_test_db(engine)

    asyncio.run(run())


def test_goals_endpoint():
    async def run():
        engine, Session = await setup_test_db()
        async with Session() as db_session:
            async def _get_db_override():
                yield db_session

            app.dependency_overrides[get_db] = _get_db_override

            uid = str(uuid.uuid4())[:8]
            user = User(email=f"goals_{uid}@example.com", password_hash="hashed_pw")
            db_session.add(user)
            await db_session.commit()
            await db_session.refresh(user)

            from app.shared.config import get_settings
            settings = get_settings()
            token = create_access_token({"sub": str(user.id)}, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
            headers = {"Authorization": f"Bearer {token}"}

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                res = await ac.get("/api/goals", headers=headers)
                assert res.status_code == 200
                goal_data = res.json()
                assert goal_data["target_hours"] == 4.0

                update_res = await ac.put("/api/goals", json={"target_hours": 5.5, "target_topics": 4, "target_mcqs": 30}, headers=headers)
                assert update_res.status_code == 200
                assert update_res.json()["target_hours"] == 5.5

            app.dependency_overrides.clear()
        await teardown_test_db(engine)

    asyncio.run(run())


def test_search_endpoint():
    async def run():
        engine, Session = await setup_test_db()
        async with Session() as db_session:
            async def _get_db_override():
                yield db_session

            app.dependency_overrides[get_db] = _get_db_override

            uid = str(uuid.uuid4())[:8]
            user = User(email=f"search_{uid}@example.com", password_hash="hashed_pw")
            db_session.add(user)
            await db_session.commit()
            await db_session.refresh(user)

            from app.shared.config import get_settings
            settings = get_settings()
            token = create_access_token({"sub": str(user.id)}, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
            headers = {"Authorization": f"Bearer {token}"}

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                res = await ac.get("/api/search?q=OS", headers=headers)
                assert res.status_code == 200
                data = res.json()
                assert "subjects" in data
                assert "topics" in data
                assert "resources" in data

            app.dependency_overrides.clear()
        await teardown_test_db(engine)

    asyncio.run(run())
