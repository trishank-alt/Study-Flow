from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.shared.dependencies import get_db, get_current_user
from app.auth.models import User
from app.schedule.service import ScheduleService
from app.schedule.schemas import (
    ScheduleItemResponse,
    ScheduleItemUpdate,
    GenerateScheduleRequest,
)

from app.schedule.calendar_service import CalendarService
from datetime import date

router = APIRouter(prefix="/schedule", tags=["Schedule"])


@router.get("", response_model=List[ScheduleItemResponse])
async def list_schedule(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ScheduleService(db)
    return await service.list_schedule(current_user.id)


@router.get("/calendar")
async def get_calendar_events(
    year: int = date.today().year,
    month: int = date.today().month,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await CalendarService.get_monthly_events(db, current_user.id, year, month)


@router.post("/generate", response_model=List[ScheduleItemResponse])
async def generate_schedule(
    request: GenerateScheduleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ScheduleService(db)
    return await service.generate_schedule(current_user.id, request)


@router.patch("/{item_id}", response_model=ScheduleItemResponse)
async def update_schedule_item(
    item_id: int,
    data: ScheduleItemUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ScheduleService(db)
    return await service.update_item(item_id, data)
from app.schedule.planner.export import ScheduleExportService
from app.schedule.availability_models import UserAvailability
from fastapi.responses import Response
from sqlalchemy import select
from pydantic import BaseModel


class AvailabilityCreate(BaseModel):
    day_of_week: int
    start_time: str
    end_time: str
    notes: str = ""


@router.get("/revision-plan")
async def get_revision_plan(
    exam_id: int,
    target_days: int = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    planner = RuleBasedPlanner()
    return await planner.generate_plan(db, current_user.id, exam_id, target_days)


@router.get("/export/ics")
async def export_ics_calendar(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    events = await CalendarService.get_monthly_events(db, current_user.id, date.today().year, date.today().month)
    ics_text = ScheduleExportService.generate_ics(events)
    return Response(content=ics_text, media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="study_schedule.ics"'})


@router.get("/availability")
async def get_availability(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(UserAvailability).where(UserAvailability.user_id == current_user.id)
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("/availability")
async def set_availability(
    data: AvailabilityCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    avail = UserAvailability(
        user_id=current_user.id,
        day_of_week=data.day_of_week,
        start_time=data.start_time,
        end_time=data.end_time,
        notes=data.notes
    )
    db.add(avail)
    await db.commit()
    await db.refresh(avail)
    return avail


