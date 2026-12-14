import os
import sys
import asyncio
import traceback
from contextlib import asynccontextmanager

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from dotenv import load_dotenv

# Load environment variables from backend/.env and root workspace .env
load_dotenv()
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.shared.config import get_settings
from app.shared.database import create_tables
from app.shared.logger import logger
from app.shared.rate_limiter import RateLimitMiddleware

# Import all models so SQLAlchemy knows about them
from app.auth.models import User  # noqa: F401
from app.subjects.models import Subject  # noqa: F401
from app.topics.models import Topic  # noqa: F401
from app.exams.models import Exam  # noqa: F401
from app.schedule.models import ScheduleItem  # noqa: F401
from app.progress.models import StudySession  # noqa: F401
from app.settings.models import UserSettings  # noqa: F401
from app.resources.models import Resource, ResourceChunk  # noqa: F401
from app.gamification.models import UserGamification  # noqa: F401
from app.goals.models import DailyGoal  # noqa: F401
from app.search.models import SearchLog  # noqa: F401
from app.bookmarks.models import Bookmark  # noqa: F401
from app.schedule.availability_models import UserAvailability  # noqa: F401

# Import routers
from app.auth.router import router as auth_router
from app.subjects.router import router as subjects_router
from app.topics.router import router as topics_router
from app.exams.router import router as exams_router
from app.schedule.router import router as schedule_router
from app.progress.router import router as progress_router
from app.settings.router import router as settings_router
from app.ai.router import router as ai_router
from app.resources.router import router as resources_router
from app.gamification.router import router as gamification_router
from app.goals.router import router as goals_router
from app.search.router import router as search_router
from app.bookmarks.router import router as bookmarks_router
from app.dashboard.router import router as dashboard_router
from app.personalization.router import router as personalization_router
from app.notifications.router import router as notifications_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Study Flow API...")
    await create_tables()
    logger.info("Database tables created")
    yield
    logger.info("Shutting down Study Flow API...")


app = FastAPI(
    title="Study Flow MVP1",
    description="A modular study flow API",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    tb = traceback.format_exc()
    with open("app_errors.log", "a", encoding="utf-8") as f:
        f.write(f"--- ERROR AT {exc.__class__.__name__} ---\n{tb}\n")
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal Server Error: {str(exc)}"}
    )


# CORS configuration
_app_settings = get_settings()
_cors_origins = []
for _raw_origin in (_app_settings.CORS_ORIGINS or "").split(","):
    _origin = _raw_origin.strip().rstrip("/")
    if not _origin:
        continue
    if _origin != "*" and "://" not in _origin:
        _origin = f"https://{_origin}"
    _cors_origins.append(_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting middleware
app.add_middleware(RateLimitMiddleware)

# Register all routers under /api prefix
app.include_router(auth_router, prefix="/api")
app.include_router(subjects_router, prefix="/api")
app.include_router(topics_router, prefix="/api")
app.include_router(exams_router, prefix="/api")
app.include_router(schedule_router, prefix="/api")
app.include_router(progress_router, prefix="/api")
app.include_router(settings_router, prefix="/api")
app.include_router(ai_router, prefix="/api")
app.include_router(resources_router, prefix="/api")
app.include_router(gamification_router, prefix="/api")
app.include_router(goals_router, prefix="/api")
app.include_router(search_router, prefix="/api")
app.include_router(bookmarks_router, prefix="/api")
app.include_router(dashboard_router, prefix="/api")
app.include_router(personalization_router, prefix="/api")
app.include_router(notifications_router, prefix="/api")




@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "version": "1.0.0"}
