from datetime import date, datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from typing import Dict, Any, List

from app.auth.models import User
from app.subjects.models import Subject
from app.topics.models import Topic
from app.exams.models import Exam
from app.progress.models import StudySession
from app.goals.models import DailyGoal
from app.gamification.service import GamificationService


class DashboardService:
    @classmethod
    async def get_dashboard_data(cls, db: AsyncSession, user: User) -> Dict[str, Any]:
        # 1. Greeting
        current_hour = datetime.now().hour
        if current_hour < 12:
            greeting = f"Good Morning, {user.full_name or user.email.split('@')[0]}"
        elif current_hour < 18:
            greeting = f"Good Afternoon, {user.full_name or user.email.split('@')[0]}"
        else:
            greeting = f"Good Evening, {user.full_name or user.email.split('@')[0]}"

        # 2. Daily Goal Progress
        today = date.today()
        # Fetch target goals
        g_stmt = select(DailyGoal).where(DailyGoal.user_id == user.id)
        g_res = await db.execute(g_stmt)
        goal_obj = g_res.scalars().first()
        target_hours = goal_obj.target_hours if goal_obj else 4.0
        target_topics = goal_obj.target_topics if goal_obj else 3

        # Compute today's study minutes
        session_stmt = (
            select(func.coalesce(func.sum(StudySession.duration_minutes), 0))
            .join(Topic, StudySession.topic_id == Topic.id)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user.id, func.date(StudySession.completed_at) == today)
        )
        session_res = await db.execute(session_stmt)
        today_minutes = session_res.scalar() or 0
        today_hours = round(today_minutes / 60.0, 1)

        # 3. Upcoming Exams
        exam_stmt = (
            select(Exam, Subject.name.label("subject_name"))
            .join(Subject, Exam.subject_id == Subject.id)
            .where(Subject.user_id == user.id, Exam.exam_date >= today)
            .order_by(Exam.exam_date.asc())
            .limit(5)
        )
        exam_res = await db.execute(exam_stmt)
        upcoming_exams = []
        for row in exam_res.all():
            exam_item, subj_name = row[0], row[1]
            days_left = (exam_item.exam_date - today).days
            upcoming_exams.append({
                "id": exam_item.id,
                "subject_name": subj_name,
                "name": exam_item.name,
                "exam_date": str(exam_item.exam_date),
                "days_left": days_left
            })

        # 4. Weakest Topics (completion < 70% or difficult topics)
        weak_stmt = (
            select(Topic, Subject.name.label("subject_name"))
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user.id, Topic.completion_percentage < 70.0)
            .order_by(Topic.completion_percentage.asc())
            .limit(5)
        )
        weak_res = await db.execute(weak_stmt)
        weakest_topics = []
        for row in weak_res.all():
            t, s_name = row[0], row[1]
            weakest_topics.append({
                "id": t.id,
                "title": t.title,
                "subject_name": s_name,
                "completion_percentage": t.completion_percentage,
                "difficulty": t.difficulty.value if hasattr(t.difficulty, "value") else str(t.difficulty)
            })

        # 5. Today's Suggested Revision
        rev_stmt = (
            select(Topic, Subject.name.label("subject_name"))
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user.id)
            .order_by(Topic.completion_percentage.asc(), Topic.id.desc())
            .limit(4)
        )
        rev_res = await db.execute(rev_stmt)
        suggested_revision = []
        for row in rev_res.all():
            t, s_name = row[0], row[1]
            suggested_revision.append({
                "id": t.id,
                "title": t.title,
                "subject_name": s_name,
                "estimated_hours": t.estimated_hours
            })

        # 6. Gamification Stats
        gamification = await GamificationService.get_or_create(db, user.id)

        return {
            "greeting": greeting,
            "today_goal": {
                "hours_studied": today_hours,
                "target_hours": target_hours,
                "target_topics": target_topics,
                "progress_pct": min(100.0, round((today_hours / max(0.1, target_hours)) * 100.0, 1))
            },
            "upcoming_exams": upcoming_exams,
            "weakest_topics": weakest_topics,
            "today_suggested_revision": suggested_revision,
            "gamification": {
                "xp": gamification.xp,
                "level": gamification.level,
                "current_streak": gamification.current_streak,
                "longest_streak": gamification.longest_streak
            }
        }
