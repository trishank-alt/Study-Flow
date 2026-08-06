from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.shared.dependencies import get_db, get_current_user
from app.auth.models import User
from app.gamification.service import GamificationService

router = APIRouter(prefix="/gamification", tags=["Gamification"])


class GamificationOut(BaseModel):
    xp: int
    level: int
    current_streak: int
    longest_streak: int
    xp_for_current_level: int
    xp_for_next_level: int
    level_progress_pct: float


@router.get("/profile", response_model=GamificationOut)
async def get_gamification_profile(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    g = await GamificationService.get_or_create(db, current_user.id)
    current_lvl_xp = GamificationService.xp_for_level(g.level)
    next_lvl_xp = GamificationService.xp_for_level(g.level + 1)
    
    needed = max(1, next_lvl_xp - current_lvl_xp)
    gained = max(0, g.xp - current_lvl_xp)
    pct = round(min(100.0, (gained / float(needed)) * 100.0), 1)

    return {
        "xp": g.xp,
        "level": g.level,
        "current_streak": g.current_streak,
        "longest_streak": g.longest_streak,
        "xp_for_current_level": current_lvl_xp,
        "xp_for_next_level": next_lvl_xp,
        "level_progress_pct": pct
    }
