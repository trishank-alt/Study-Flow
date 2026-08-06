from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, List, Any

from app.shared.dependencies import get_db, get_current_user
from app.auth.models import User
from app.search.service import SearchService

router = APIRouter(prefix="/search", tags=["Search"])


@router.get("", response_model=Dict[str, List[Dict[str, Any]]])
async def search_all(
    q: str = Query(..., min_length=1, description="Search query string"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await SearchService.search_all(db, current_user.id, q)
