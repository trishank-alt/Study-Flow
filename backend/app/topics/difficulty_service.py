from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.topics.models import Topic, DifficultyLevel
from app.progress.models import StudySession


class TopicDifficultyEngine:
    @classmethod
    async def recalculate_difficulty(cls, db: AsyncSession, topic_id: int) -> Optional[Topic]:
        stmt = select(Topic).where(Topic.id == topic_id)
        res = await db.execute(stmt)
        topic = res.scalars().first()
        if not topic:
            return None

        # Fetch total study minutes spent on this topic
        sess_stmt = (
            select(func.coalesce(func.sum(StudySession.duration_minutes), 0))
            .where(StudySession.topic_id == topic_id)
        )
        sess_res = await db.execute(sess_stmt)
        total_mins = sess_res.scalar() or 0
        hours_spent = total_mins / 60.0

        # Heuristic: Compare actual hours spent vs estimated hours
        ratio = hours_spent / max(0.5, topic.estimated_hours)

        if ratio >= 2.0 or topic.completion_percentage < 30.0:
            topic.difficulty = DifficultyLevel.HARD
        elif ratio >= 1.0 or topic.completion_percentage < 70.0:
            topic.difficulty = DifficultyLevel.MEDIUM
        else:
            topic.difficulty = DifficultyLevel.EASY

        await db.commit()
        await db.refresh(topic)
        return topic
