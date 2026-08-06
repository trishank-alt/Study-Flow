from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.shared.dependencies import get_db, get_current_user
from app.auth.models import User
from app.progress.service import ProgressService
from app.progress.schemas import StudySessionCreate, StudySessionResponse, DashboardStats

from app.progress.analytics import AnalyticsService
from typing import List, Dict, Any

router = APIRouter(prefix="/progress", tags=["Progress"])


@router.post("/sessions", response_model=StudySessionResponse, status_code=201)
async def log_session(
    data: StudySessionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ProgressService(db)
    return await service.log_session(data, current_user.id)


@router.get("/dashboard", response_model=DashboardStats)
async def get_dashboard(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ProgressService(db)
    return await service.get_dashboard(current_user.id)


@router.get("/heatmap")
async def get_heatmap(
    days: int = 90,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.get_heatmap_data(db, current_user.id, days)


@router.get("/consistency")
async def get_consistency(
    days: int = 30,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.get_consistency_score(db, current_user.id, days)


@router.get("/distribution")
async def get_distribution(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.get_subject_distribution(db, current_user.id)


@router.get("/history")
async def get_history(
    limit: int = 30,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.get_study_history(db, current_user.id, limit)

