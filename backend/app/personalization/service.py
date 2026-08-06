from datetime import date, datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Dict, Any, List

from app.subjects.models import Subject
from app.topics.models import Topic
from app.progress.models import StudySession
from app.search.models import SearchLog


class LearningProfileService:
    @classmethod
    async def get_derived_profile(cls, db: AsyncSession, user_id: int) -> Dict[str, Any]:
        """
        Calculates user's LearningProfile dynamically as derived data from:
        - Study Sessions
        - Topic Completions
        - Search Logs
        """
        # 1. Average Session Minutes
        avg_stmt = (
            select(func.coalesce(func.avg(StudySession.duration_minutes), 30.0))
            .join(Topic, StudySession.topic_id == Topic.id)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user_id)
        )
        avg_res = await db.execute(avg_stmt)
        avg_session_mins = round(float(avg_res.scalar() or 30.0), 1)

        # 2. Preferred Study Time (hour slot with max completed sessions)
        hour_stmt = (
            select(
                func.extract("hour", StudySession.completed_at).label("study_hour"),
                func.count(StudySession.id).label("cnt")
            )
            .join(Topic, StudySession.topic_id == Topic.id)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user_id)
            .group_by("study_hour")
            .order_by(func.count(StudySession.id).desc())
            .limit(1)
        )
        hour_res = await db.execute(hour_stmt)
        top_hour_row = hour_res.first()
        if top_hour_row and top_hour_row[0] is not None:
            hr = int(top_hour_row[0])
            preferred_time = f"{hr:02d}:00 - {(hr+2)%24:02d}:00"
        else:
            preferred_time = "Evening (20:00 - 22:00)"

        # 3. Weak Topics (topics with completion < 50% or low progress)
        weak_stmt = (
            select(Topic.title, Subject.name)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user_id, Topic.completion_percentage < 50.0)
            .order_by(Topic.completion_percentage.asc())
            .limit(5)
        )
        weak_res = await db.execute(weak_stmt)
        weak_topics = [f"{row[0]} ({row[1]})" for row in weak_res.all()]

        # 4. Consistency Score (30 day window)
        end_date = date.today()
        start_date = end_date - timedelta(days=30)
        stmt_days = (
            select(func.count(func.distinct(func.date(StudySession.completed_at))))
            .join(Topic, StudySession.topic_id == Topic.id)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user_id, func.date(StudySession.completed_at) >= start_date)
        )
        days_res = await db.execute(stmt_days)
        active_days = days_res.scalar() or 0
        consistency_score = round(active_days / 30.0, 2)

        # 5. Subject Mastery Dictionary
        subj_stmt = (
            select(
                Subject.name,
                func.coalesce(func.avg(Topic.completion_percentage), 0.0)
            )
            .join(Topic, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user_id)
            .group_by(Subject.id, Subject.name)
        )
        subj_res = await db.execute(subj_stmt)
        subject_mastery = {row[0]: round(float(row[1]), 1) for row in subj_res.all()}

        return {
            "average_session_minutes": avg_session_mins,
            "preferred_study_time": preferred_time,
            "weak_topics": weak_topics,
            "consistency_score": consistency_score,
            "preferred_session_length": f"{int(avg_session_mins)} min",
            "subject_mastery": subject_mastery,
            "last_computed": str(datetime.now())
        }
