from datetime import date, timedelta
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exams.models import Exam
from app.schedule.planner.base import PlannerStrategy
from app.subjects.models import Subject
from app.topics.models import Topic


class RuleBasedPlanner(PlannerStrategy):
    async def generate_plan(
        self,
        db: AsyncSession,
        user_id: int,
        exam_id: int,
        target_days: Optional[int] = None,
    ) -> Dict[str, Any]:
        # Fetch Exam owned by user
        exam_stmt = (
            select(Exam)
            .join(Subject, Exam.subject_id == Subject.id)
            .where(Exam.id == exam_id, Subject.user_id == user_id)
        )
        exam_res = await db.execute(exam_stmt)
        exam = exam_res.scalars().first()
        if not exam:
            return {"error": "Exam not found"}

        today = date.today()
        days_until_exam = (exam.exam_date - today).days
        total_days = target_days or max(1, min(14, days_until_exam))

        # Fetch Topics for the Exam's Subject
        top_stmt = (
            select(Topic)
            .where(Topic.subject_id == exam.subject_id)
            .order_by(
                Topic.difficulty.desc(),
                Topic.completion_percentage.asc()
            )
        )
        top_res = await db.execute(top_stmt)
        topics = top_res.scalars().all()

        if not topics:
            return {
                "exam_name": exam.name,
                "days_total": total_days,
                "plan": []
            }

        # Partition topics into Day 1, Day 2 ... Day N
        plan = []
        topics_per_day = max(1, (len(topics) + total_days - 1) // total_days)

        for day_idx in range(total_days):
            day_num = day_idx + 1
            day_date = str(today + timedelta(days=day_idx))
            chunk = topics[day_idx * topics_per_day : (day_idx + 1) * topics_per_day]
            if not chunk:
                break

            day_topics = [
                {
                    "id": t.id,
                    "title": t.title,
                    "difficulty": t.difficulty.value if hasattr(t.difficulty, "value") else str(t.difficulty),
                    "estimated_hours": t.estimated_hours,
                    "completion_percentage": t.completion_percentage
                }
                for t in chunk
            ]
            plan.append({
                "day": f"Day {day_num}",
                "date": day_date,
                "topics": day_topics
            })

        return {
            "exam_id": exam.id,
            "exam_name": exam.name,
            "exam_date": str(exam.exam_date),
            "days_until_exam": days_until_exam,
            "total_days": len(plan),
            "plan": plan
        }
