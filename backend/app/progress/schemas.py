from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional, List


class StudySessionCreate(BaseModel):
    topic_id: int
    duration_minutes: int
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    notes: Optional[str] = None
    rating: Optional[int] = None


class StudySessionResponse(BaseModel):
    id: int
    topic_id: int
    duration_minutes: int
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None
    rating: Optional[int] = None
    topic_title: Optional[str] = None
    subject_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class DashboardStats(BaseModel):
    total_hours: float
    weekly_hours: float
    study_streak: int
    total_subjects: int
    total_topics: int
    overall_completion: float
    upcoming_exams: int
    recent_sessions: List[StudySessionResponse] = []
