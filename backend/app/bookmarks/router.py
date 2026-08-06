from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import List, Optional

from app.shared.dependencies import get_db, get_current_user
from app.auth.models import User
from app.bookmarks.models import Bookmark

router = APIRouter(prefix="/bookmarks", tags=["Bookmarks"])


class BookmarkCreate(BaseModel):
    entity_type: str
    entity_id: Optional[int] = None
    title: str
    notes: Optional[str] = None


class BookmarkResponse(BookmarkCreate):
    id: int
    user_id: int


@router.get("", response_model=List[BookmarkResponse])
async def list_bookmarks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    stmt = select(Bookmark).where(Bookmark.user_id == current_user.id).order_by(Bookmark.created_at.desc())
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("", response_model=BookmarkResponse, status_code=status.HTTP_201_CREATED)
async def create_bookmark(
    data: BookmarkCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    bm = Bookmark(
        user_id=current_user.id,
        entity_type=data.entity_type,
        entity_id=data.entity_id,
        title=data.title,
        notes=data.notes
    )
    db.add(bm)
    await db.commit()
    await db.refresh(bm)
    return bm


@router.delete("/{bookmark_id}")
async def delete_bookmark(
    bookmark_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    stmt = select(Bookmark).where(Bookmark.id == bookmark_id, Bookmark.user_id == current_user.id)
    res = await db.execute(stmt)
    bm = res.scalars().first()
    if not bm:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    await db.delete(bm)
    await db.commit()
    return {"message": "Bookmark removed"}
