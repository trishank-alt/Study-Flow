from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any

from app.shared.dependencies import get_db, get_current_user
from app.auth.models import User
from app.personalization.service import LearningProfileService

router = APIRouter(prefix="/personalization", tags=["Personalization"])


@router.get("/profile", response_model=Dict[str, Any])
async def get_learning_profile(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await LearningProfileService.get_derived_profile(db, current_user.id)
