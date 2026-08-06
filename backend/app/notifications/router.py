from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any

from app.shared.dependencies import get_db, get_current_user
from app.auth.models import User
from app.notifications.service import SmartNotificationEngine

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("/recommendations", response_model=List[Dict[str, Any]])
async def get_smart_recommendations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await SmartNotificationEngine.evaluate_rules(db, current_user.id)
