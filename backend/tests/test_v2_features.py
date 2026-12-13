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

                # Verify searching an uploaded resource (even without topic_id) works cleanly
                from app.resources.models import Resource
                resource = Resource(
                    user_id=user.id,
                    title="OS Kernel Notes",
                    filename="os_kernel.pdf",
                    content_type="application/pdf",
                    resource_type="NOTE",
                )
                db_session.add(resource)
                await db_session.commit()

                res_match = await ac.get("/api/search?q=Kernel", headers=headers)
                assert res_match.status_code == 200
                matched = res_match.json()["resources"]
                assert len(matched) == 1
                assert matched[0]["title"] == "OS Kernel Notes"
                assert matched[0]["file_path"] == "os_kernel.pdf"

            app.dependency_overrides.clear()
        await teardown_test_db(engine)

    asyncio.run(run())


def test_revision_plan_and_heatmap_endpoints():
    async def run():
        engine, Session = await setup_test_db()
        async with Session() as db_session:
            async def _get_db_override():
                yield db_session

            app.dependency_overrides[get_db] = _get_db_override

            from datetime import date, timedelta
            from app.subjects.models import Subject
            from app.topics.models import Topic, DifficultyLevel
            from app.exams.models import Exam
            from app.progress.models import StudySession

            uid = str(uuid.uuid4())[:8]
            user = User(email=f"plan_{uid}@example.com", password_hash="hashed_pw")
            db_session.add(user)
            await db_session.commit()
            await db_session.refresh(user)

            subj = Subject(user_id=user.id, name="Databases")
            db_session.add(subj)
            await db_session.commit()
            await db_session.refresh(subj)

            topic = Topic(subject_id=subj.id, title="Indexing", difficulty=DifficultyLevel.HARD, estimated_hours=3.0)
            exam = Exam(subject_id=subj.id, name="DB Midterm", exam_date=date.today() + timedelta(days=3))
            db_session.add_all([topic, exam])
            await db_session.commit()
            await db_session.refresh(topic)
            await db_session.refresh(exam)

            session = StudySession(topic_id=topic.id, duration_minutes=45)
            db_session.add(session)
            await db_session.commit()

            from app.shared.config import get_settings
            settings = get_settings()
            token = create_access_token({"sub": str(user.id)}, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
            headers = {"Authorization": f"Bearer {token}"}

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                plan_res = await ac.get(f"/api/schedule/revision-plan?exam_id={exam.id}", headers=headers)
                assert plan_res.status_code == 200
                plan_data = plan_res.json()
                assert plan_data["exam_name"] == "DB Midterm"
                assert len(plan_data["plan"]) >= 1

                heatmap_res = await ac.get("/api/progress/heatmap?days=7", headers=headers)
                assert heatmap_res.status_code == 200
                heatmap_data = heatmap_res.json()
                today_entry = next(item for item in heatmap_data if item["date"] == str(date.today()))
                assert today_entry["minutes"] == 45
                assert today_entry["intensity"] == 2

            app.dependency_overrides.clear()
        await teardown_test_db(engine)

    asyncio.run(run())
