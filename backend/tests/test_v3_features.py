import pytest
import asyncio
import uuid
from httpx import AsyncClient, ASGITransport
from main import app
from app.auth.security import create_access_token
from app.auth.models import User
from tests.conftest import setup_test_db, teardown_test_db
from app.shared.dependencies import get_db
from app.shared.config import get_settings


def test_personalization_profile_endpoint():
    async def run():
        engine, Session = await setup_test_db()
        async with Session() as db_session:
            async def _get_db_override():
                yield db_session

            app.dependency_overrides[get_db] = _get_db_override

            uid = str(uuid.uuid4())[:8]
            user = User(email=f"pers_{uid}@example.com", password_hash="hashed_pw")
            db_session.add(user)
            await db_session.commit()
            await db_session.refresh(user)

            settings = get_settings()
            token = create_access_token({"sub": str(user.id)}, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
            headers = {"Authorization": f"Bearer {token}"}

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                res = await ac.get("/api/personalization/profile", headers=headers)
                assert res.status_code == 200
                data = res.json()
                assert "average_session_minutes" in data
                assert "preferred_study_time" in data
                assert "weak_topics" in data
                assert "consistency_score" in data

            app.dependency_overrides.clear()
        await teardown_test_db(engine)

    asyncio.run(run())


def test_notifications_recommendations_endpoint():
    async def run():
        engine, Session = await setup_test_db()
        async with Session() as db_session:
            async def _get_db_override():
                yield db_session

            app.dependency_overrides[get_db] = _get_db_override

            uid = str(uuid.uuid4())[:8]
            user = User(email=f"notif_{uid}@example.com", password_hash="hashed_pw")
            db_session.add(user)
            await db_session.commit()
            await db_session.refresh(user)

            settings = get_settings()
            token = create_access_token({"sub": str(user.id)}, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
            headers = {"Authorization": f"Bearer {token}"}

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                res = await ac.get("/api/notifications/recommendations", headers=headers)
                assert res.status_code == 200
                data = res.json()
                assert isinstance(data, list)

            app.dependency_overrides.clear()
        await teardown_test_db(engine)

    asyncio.run(run())
