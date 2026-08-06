from datetime import date, datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, extract, func
from typing import Dict, Any, List

from app.subjects.models import Subject
from app.topics.models import Topic
from app.exams.models import Exam
from app.schedule.models import ScheduleItem
from app.progress.models import StudySession


class CalendarService:
    @classmethod
    async def get_monthly_events(cls, db: AsyncSession, user_id: int, year: int, month: int) -> List[Dict[str, Any]]:
        events = []

        # 1. Exams
        exam_stmt = (
            select(Exam, Subject.name.label("subject_name"))
            .join(Subject, Exam.subject_id == Subject.id)
            .where(
                Subject.user_id == user_id,
                extract("year", Exam.exam_date) == year,
                extract("month", Exam.exam_date) == month
            )
        )
        exam_res = await db.execute(exam_stmt)
        for row in exam_res.all():
            ex, s_name = row[0], row[1]
            events.append({
                "id": f"exam-{ex.id}",
                "date": str(ex.exam_date),
                "title": f"EXAM: {ex.name} ({s_name})",
                "type": "exam",
                "color": "#ef4444"
            })

        # 2. Schedule Items
        sched_stmt = (
            select(ScheduleItem, Topic.title.label("topic_title"), Subject.name.label("subject_name"))
            .join(Topic, ScheduleItem.topic_id == Topic.id)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(
                Subject.user_id == user_id,
                extract("year", ScheduleItem.scheduled_date) == year,
                extract("month", ScheduleItem.scheduled_date) == month
            )
        )
        sched_res = await db.execute(sched_stmt)
        for row in sched_res.all():
            sc, t_title, s_name = row[0], row[1], row[2]
            events.append({
                "id": f"sched-{sc.id}",
                "date": str(sc.scheduled_date),
                "title": f"{t_title} ({s_name})",
                "type": "schedule",
                "completed": sc.completed,
                "planned_minutes": sc.planned_minutes,
                "color": "#3b82f6"
            })

        # 3. Study Sessions Completed
        sess_stmt = (
            select(
                func.date(StudySession.completed_at).label("sess_date"),
                func.sum(StudySession.duration_minutes).label("total_minutes"),
                func.count(StudySession.id).label("session_count")
            )
            .join(Topic, StudySession.topic_id == Topic.id)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(
                Subject.user_id == user_id,
                extract("year", StudySession.completed_at) == year,
                extract("month", StudySession.completed_at) == month
            )
            .group_by(func.date(StudySession.completed_at))
        )
        sess_res = await db.execute(sess_stmt)
        for row in sess_res.all():
            s_date, total_mins, count = row[0], row[1], row[2]
            events.append({
                "id": f"session-summary-{s_date}",
                "date": str(s_date),
                "title": f"Studied {round(total_mins/60.0, 1)}h ({count} sessions)",
                "type": "session_summary",
                "duration_minutes": total_mins,
                "color": "#10b981"
            })

        return events
