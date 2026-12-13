import pytest
import asyncio
import uuid
from httpx import AsyncClient, ASGITransport
from main import app
from app.auth.security import create_access_token
from app.auth.models import User
from tests.conftest import setup_test_db, teardown_test_db
from app.shared.dependencies import get_db
from app.shared.rate_limiter import (
    limiter,
    RateLimitRule,
    AUTH_HOURLY_RULE,
    UNAUTH_BURST_RULE,
    UNAUTH_HOURLY_RULE,
    SEARCH_RULE,
)
from app.shared.config import get_settings


def test_sliding_window_rate_limiter_unit():
    limiter.reset()

    # Rule: 3 requests per 10 seconds
    rule = RateLimitRule(max_requests=3, window_seconds=10, name="test_burst")

    # First 3 requests must pass
    allowed, retry_after, remaining, limit = limiter.check_and_record("test_key", [rule])
    assert allowed is True
    assert remaining == 2
    assert limit == 3

    allowed, retry_after, remaining, limit = limiter.check_and_record("test_key", [rule])
    assert allowed is True
    assert remaining == 1

    allowed, retry_after, remaining, limit = limiter.check_and_record("test_key", [rule])
    assert allowed is True
    assert remaining == 0

    # 4th request must be rate limited
    allowed, retry_after, remaining, limit = limiter.check_and_record("test_key", [rule])
    assert allowed is False
    assert retry_after > 0
    assert remaining == 0


def test_unauthenticated_rate_limiting():
    async def run():
        limiter.reset()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            # First 3 unauthenticated requests to an endpoint should succeed
            for i in range(3):
                res = await ac.get("/api/auth/me")
                # /api/auth/me without token returns 401, but rate limit allowed it through
                assert res.status_code == 401
                assert "X-RateLimit-Limit" in res.headers

            # 4th unauthenticated request should trigger rate limit (429) due to burst limit (3 / min)
            res4 = await ac.get("/api/auth/me")
            assert res4.status_code == 429
            data = res4.json()
            assert "Rate limit exceeded" in data["detail"]
            assert "retry_after" in data
            assert int(res4.headers.get("Retry-After", "0")) > 0
            assert res4.headers.get("X-RateLimit-Remaining") == "0"

    asyncio.run(run())


def test_authenticated_rate_limiting_higher_limit():
    async def run():
        limiter.reset()
        engine, Session = await setup_test_db()
        async with Session() as db_session:
            async def _get_db_override():
                yield db_session

            app.dependency_overrides[get_db] = _get_db_override

            uid = str(uuid.uuid4())[:8]
            user = User(email=f"ratelimit_{uid}@example.com", password_hash="hashed_pw", full_name="RateLimit User")
            db_session.add(user)
            await db_session.commit()
            await db_session.refresh(user)

            settings = get_settings()
            token = create_access_token({"sub": str(user.id)}, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
            headers = {"Authorization": f"Bearer {token}"}

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                # Authenticated user should easily pass more than 3 requests (up to 5000/hr)
                for _ in range(6):
                    res = await ac.get("/api/auth/me", headers=headers)
                    assert res.status_code == 200
                    assert res.headers.get("X-RateLimit-Limit") == "5000"

            app.dependency_overrides.clear()
        await teardown_test_db(engine)

    asyncio.run(run())


def test_search_api_rate_limiting():
    async def run():
        limiter.reset()
        engine, Session = await setup_test_db()
        async with Session() as db_session:
            async def _get_db_override():
                yield db_session

            app.dependency_overrides[get_db] = _get_db_override

            uid = str(uuid.uuid4())[:8]
            user = User(email=f"search_{uid}@example.com", password_hash="hashed_pw", full_name="Search User")
            db_session.add(user)
            await db_session.commit()
            await db_session.refresh(user)

            settings = get_settings()
            token = create_access_token({"sub": str(user.id)}, settings.JWT_SECRET_KEY, settings.JWT_ALGORITHM)
            headers = {"Authorization": f"Bearer {token}"}

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
                # Send 30 search requests (all should succeed)
                for _ in range(30):
                    res = await ac.get("/api/search?q=test", headers=headers)
                    assert res.status_code == 200
                    assert res.headers.get("X-RateLimit-Limit") == "30"

                # 31st search request within 1 min must hit 429
                res31 = await ac.get("/api/search?q=test", headers=headers)
                assert res31.status_code == 429
                assert "Rate limit exceeded" in res31.json()["detail"]
                assert int(res31.headers.get("Retry-After", "0")) > 0

                # Other non-search endpoints should still work fine for this authenticated user
                me_res = await ac.get("/api/auth/me", headers=headers)
                assert me_res.status_code == 200

            app.dependency_overrides.clear()
        await teardown_test_db(engine)

    asyncio.run(run())


def test_health_check_exempt_from_rate_limiting():
    async def run():
        limiter.reset()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            # Health check should not be rate limited even if invoked repeatedly
            for _ in range(10):
                res = await ac.get("/api/health")
                assert res.status_code == 200
                assert res.json() == {"status": "healthy", "version": "1.0.0"}

    asyncio.run(run())


def test_cors_options_exempt_from_rate_limiting():
    async def run():
        limiter.reset()
        cors_headers = {
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        }
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            # Preflight OPTIONS requests should never be rate limited (even if sent 20+ times)
            for _ in range(20):
                res = await ac.options("/api/auth/login", headers=cors_headers)
                assert res.status_code == 200
                assert res.status_code != 429

    asyncio.run(run())
