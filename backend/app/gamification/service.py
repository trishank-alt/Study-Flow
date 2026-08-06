import math
from datetime import date, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.gamification.models import UserGamification


class GamificationService:
    @staticmethod
    def calculate_level(xp: int) -> int:
        """Level formula: Level = floor(sqrt(XP / 50)) + 1"""
        if xp <= 0:
            return 1
        return math.floor(math.sqrt(xp / 50.0)) + 1

    @staticmethod
    def xp_for_level(level: int) -> int:
        """XP needed for a target level."""
        if level <= 1:
            return 0
        return int((level - 1) ** 2 * 50)

    @classmethod
    async def get_or_create(cls, db: AsyncSession, user_id: int) -> UserGamification:
        result = await db.execute(select(UserGamification).where(UserGamification.user_id == user_id))
        gamification = result.scalars().first()
        if not gamification:
            gamification = UserGamification(user_id=user_id, xp=0, level=1, current_streak=0, longest_streak=0)
            db.add(gamification)
            await db.commit()
            await db.refresh(gamification)
        return gamification

    @classmethod
    async def record_study_activity(cls, db: AsyncSession, user_id: int, duration_minutes: int, xp_earned: int = None) -> UserGamification:
        gamification = await cls.get_or_create(db, user_id)

        # Default XP: +10 XP per 15 minutes studied (min 5 XP)
        if xp_earned is None:
            xp_earned = max(5, int((duration_minutes / 15.0) * 10))

        gamification.xp += xp_earned
        gamification.level = cls.calculate_level(gamification.xp)

        today = date.today()
        if gamification.last_study_date is None:
            gamification.current_streak = 1
            gamification.longest_streak = 1
            gamification.last_study_date = today
        elif gamification.last_study_date == today:
            # Already studied today, streak stays the same
            pass
        elif gamification.last_study_date == today - timedelta(days=1):
            # Consecutive day!
            gamification.current_streak += 1
            if gamification.current_streak > gamification.longest_streak:
                gamification.longest_streak = gamification.current_streak
            gamification.last_study_date = today
        else:
            # Missed a day
            gamification.current_streak = 1
            gamification.last_study_date = today

        await db.commit()
        await db.refresh(gamification)
        return gamification
