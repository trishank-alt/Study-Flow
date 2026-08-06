from datetime import date, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Dict, Any

from app.subjects.models import Subject
from app.topics.models import Topic
from app.exams.models import Exam
from app.progress.models import StudySession


class SmartNotificationEngine:
    @classmethod
    async def evaluate_rules(cls, db: AsyncSession, user_id: int) -> List[Dict[str, Any]]:
        """
        Evaluates behavioral rules on DB activity to generate smart recommendations.
        """
        recommendations = []
        today = date.today()

        # Rule 1: Detect Stale Subjects (Not studied for > 5 days)
        subjs_stmt = select(Subject).where(Subject.user_id == user_id)
        subjs_res = await db.execute(subjs_stmt)
        subjects = subjs_res.scalars().all()

        for subj in subjects:
            last_sess_stmt = (
                select(func.max(StudySession.completed_at))
                .join(Topic, StudySession.topic_id == Topic.id)
                .where(Topic.subject_id == subj.id)
            )
            last_res = await db.execute(last_sess_stmt)
            last_date = last_res.scalar()

            if last_date:
                days_since = (today - last_date.date()).days
            else:
                days_since = 7 # Never studied or > 5 days

            if days_since >= 5:
                # Find top 2 topics in this subject needing study
                top_stmt = (
                    select(Topic)
                    .where(Topic.subject_id == subj.id, Topic.completion_percentage < 100.0)
                    .order_by(Topic.completion_percentage.asc())
                    .limit(2)
                )
                top_res = await db.execute(top_stmt)
                rec_topics = top_res.scalars().all()

                topic_chunks = [
                    {"title": t.title, "recommended_minutes": int(t.estimated_hours * 30)}
                    for t in rec_topics
                ]

                recommendations.append({
                    "rule": "STALE_SUBJECT",
                    "subject_id": subj.id,
                    "subject_name": subj.name,
                    "days_inactive": days_since,
                    "message": f"You haven't studied {subj.name} for {days_since} days.",
                    "recommended_chunks": topic_chunks
                })

        # Rule 2: Upcoming Exam Urgency (Within 7 days)
        exam_stmt = (
            select(Exam, Subject.name)
            .join(Subject, Exam.subject_id == Subject.id)
            .where(Subject.user_id == user_id, Exam.exam_date >= today, Exam.exam_date <= today + timedelta(days=7))
        )
        exam_res = await db.execute(exam_stmt)
        for row in exam_res.all():
            ex, s_name = row[0], row[1]
            days_left = (ex.exam_date - today).days
            recommendations.append({
                "rule": "EXAM_APPROACHING",
                "exam_id": ex.id,
                "exam_name": ex.name,
                "subject_name": s_name,
                "days_left": days_left,
                "message": f"Exam '{ex.name}' ({s_name}) is in {days_left} days! Generate a revision plan now.",
                "recommended_chunks": []
            })

        return recommendations
