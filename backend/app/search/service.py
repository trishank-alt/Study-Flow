from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, String
from typing import List, Dict, Any

from app.subjects.models import Subject
from app.topics.models import Topic
from app.resources.models import Resource
from app.search.models import SearchLog


class SearchService:
    @classmethod
    async def search_all(cls, db: AsyncSession, user_id: int, query: str) -> Dict[str, List[Dict[str, Any]]]:
        if not query or not query.strip():
            return {"subjects": [], "topics": [], "resources": []}

        q = f"%{query.strip()}%"

        # Search Subjects
        subj_stmt = select(Subject).where(Subject.user_id == user_id, Subject.name.ilike(q)).limit(10)
        subj_res = await db.execute(subj_stmt)
        subjects = [
            {"id": s.id, "title": s.name, "type": "subject", "subtitle": "Subject"}
            for s in subj_res.scalars().all()
        ]

        # Search Topics
        top_stmt = (
            select(Topic)
            .join(Subject, Topic.subject_id == Subject.id)
            .where(Subject.user_id == user_id, or_(Topic.title.ilike(q), Topic.difficulty.cast(String).ilike(q)))
            .limit(15)
        )
        top_res = await db.execute(top_stmt)
        topics = [
            {
                "id": t.id,
                "title": t.title,
                "type": "topic",
                "subject_id": t.subject_id,
                "subtitle": f"Topic • Difficulty: {t.difficulty.value if hasattr(t.difficulty, 'value') else t.difficulty}"
            }
            for t in top_res.scalars().all()
        ]

        # Search Resources
        res_stmt = (
            select(Resource)
            .where(
                Resource.user_id == user_id,
                or_(
                    Resource.title.ilike(q),
                    Resource.filename.ilike(q),
                    Resource.resource_type.ilike(q),
                ),
            )
            .limit(10)
        )
        res_res = await db.execute(res_stmt)
        resources = [
            {
                "id": r.id,
                "title": r.title or r.filename,
                "type": "resource",
                "file_path": r.filename,
                "subtitle": f"Resource ({r.resource_type})",
            }
            for r in res_res.scalars().all()
        ]

        # Log search query
        log_entry = SearchLog(user_id=user_id, query=query.strip())
        db.add(log_entry)
        await db.commit()

        return {
            "subjects": subjects,
            "topics": topics,
            "resources": resources
        }
