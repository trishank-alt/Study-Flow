from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional

from app.shared.dependencies import get_db, get_current_user
from app.auth.models import User
from app.goals.models import DailyGoal

router = APIRouter(prefix="/goals", tags=["Daily Goals"])


class GoalSchema(BaseModel):
    target_hours: float
    target_topics: int
    target_mcqs: int


class GoalResponse(GoalSchema):
    id: int
    user_id: int


@router.get("", response_model=GoalResponse)
async def get_user_goals(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(DailyGoal).where(DailyGoal.user_id == current_user.id))
    goal = result.scalars().first()
    if not goal:
        goal = DailyGoal(user_id=current_user.id, target_hours=4.0, target_topics=3, target_mcqs=25)
        db.add(goal)
        await db.commit()
        await db.refresh(goal)
    return goal


@router.put("", response_model=GoalResponse)
async def update_user_goals(
    data: GoalSchema,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = await db.execute(select(DailyGoal).where(DailyGoal.user_id == current_user.id))
    goal = result.scalars().first()
    if not goal:
        goal = DailyGoal(user_id=current_user.id)
        db.add(goal)

    goal.target_hours = data.target_hours
    goal.target_topics = data.target_topics
    goal.target_mcqs = data.target_mcqs

    await db.commit()
    await db.refresh(goal)
    return goal
