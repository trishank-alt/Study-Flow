from datetime import date, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Dict, Any, List

from app.subjects.models import Subject
from app.topics.models import Topic
from app.progress.models import StudySession


class AnalyticsService:
    @classmethod
    async def get_heatmap_data(cls, db: AsyncSession, user_id: int, days: int = 90) -> List[Dict[str, Any]]:
        end_date = date.today()
        start_date = end_date - timedelta(days=days)

        stmt = (
            select(
                func.date(StudySession.completed_at).label("study_date"),
                func.sum(StudySession.duration_minutes).label("total_minutes")
            )
            .join(Topic, StudySession.topic_id == Topic.id)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user_id, func.date(StudySession.completed_at) >= start_date)
            .group_by(func.date(StudySession.completed_at))
        )
        res = await db.execute(stmt)
        date_map = {str(row[0]): row[1] for row in res.all()}

        heatmap = []
        curr = start_date
        while curr <= end_date:
            curr_str = str(curr)
            mins = date_map.get(curr_str, 0)
            heatmap.append({
                "date": curr_str,
                "minutes": mins,
                "intensity": 0 if mins == 0 else (1 if mins < 30 else (2 if mins < 90 else 3))
            })
            curr += timedelta(days=1)

        return heatmap

    @classmethod
    async def get_consistency_score(cls, db: AsyncSession, user_id: int, days: int = 30) -> Dict[str, Any]:
        end_date = date.today()
        start_date = end_date - timedelta(days=days)

        stmt = (
            select(func.count(func.distinct(func.date(StudySession.completed_at))))
            .join(Topic, StudySession.topic_id == Topic.id)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user_id, func.date(StudySession.completed_at) >= start_date)
        )
        res = await db.execute(stmt)
        active_days = res.scalar() or 0
        score = round(active_days / float(days), 2)

        return {
            "period_days": days,
            "active_days": active_days,
            "consistency_score": score,
            "percentage": int(score * 100)
        }

    @classmethod
    async def get_subject_distribution(cls, db: AsyncSession, user_id: int) -> List[Dict[str, Any]]:
        stmt = (
            select(
                Subject.name.label("subject_name"),
                func.coalesce(func.sum(StudySession.duration_minutes), 0).label("total_minutes")
            )
            .join(Topic, Topic.subject_id == Subject.id)
            .join(StudySession, StudySession.topic_id == Topic.id)
            .where(Subject.user_id == user_id)
            .group_by(Subject.id, Subject.name)
        )
        res = await db.execute(stmt)
        return [
            {"subject_name": row[0], "total_minutes": row[1], "hours": round(row[1] / 60.0, 1)}
            for row in res.all()
        ]

    @classmethod
    async def get_study_history(cls, db: AsyncSession, user_id: int, limit: int = 30) -> List[Dict[str, Any]]:
        stmt = (
            select(
                StudySession.id,
                StudySession.duration_minutes,
                StudySession.completed_at,
                StudySession.notes,
                StudySession.rating,
                Topic.title.label("topic_title"),
                Subject.name.label("subject_name")
            )
            .join(Topic, StudySession.topic_id == Topic.id)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user_id)
            .order_by(StudySession.completed_at.desc())
            .limit(limit)
        )
        res = await db.execute(stmt)
        return [
            {
                "id": row[0],
                "duration_minutes": row[1],
                "completed_at": str(row[2]),
                "notes": row[3],
                "rating": row[4],
                "topic_title": row[5],
                "subject_name": row[6]
            }
            for row in res.all()
        ]
