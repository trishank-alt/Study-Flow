from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.shared.dependencies import get_db, get_current_user
from app.auth.models import User
from app.resources.service import ResourceService
from app.resources.rag_service import RAGService
from app.resources.schemas import (
    ResourceResponse,
    ResourceUploadResponse,
    ResourceAskRequest,
    ResourceAskResponse,
    ReindexAllResponse,
    ResourceQuizRequest,
    ResourceQuizResponse,
)

router = APIRouter(prefix="/resources", tags=["Resources"])


@router.post("", response_model=ResourceUploadResponse)
async def upload_resource(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    subject_id: Optional[int] = Form(None),
    topic_id: Optional[int] = Form(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    service = ResourceService(db)
    resource = await service.upload_resource(
        user_id=current_user.id,
        title=title,
        filename=file.filename or "upload",
        content_type=file.content_type or "application/octet-stream",
        file_content=content,
        subject_id=subject_id,
        topic_id=topic_id,
        background_tasks=background_tasks,
    )
    return ResourceUploadResponse(
        message="Resource uploaded. AI summary generation is in progress in the background.",
        resource=ResourceResponse.model_validate(resource),
    )


@router.get("", response_model=List[ResourceResponse])
async def list_resources(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ResourceService(db)
    rows = await service.list_resources(current_user.id)
    return [ResourceResponse.model_validate(r) for r in rows]


@router.post("/ask", response_model=ResourceAskResponse)
async def ask_resources(
    payload: ResourceAskRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await RAGService.ask(
            db=db,
            user_id=current_user.id,
            query=payload.query.strip(),
            history=payload.history,
            subject_id=payload.subject_id,
            topic_id=payload.topic_id,
            resource_ids=payload.resource_ids,
            resource_type=payload.resource_type,
            top_k=payload.top_k,
        )
        return ResourceAskResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG query failed: {str(e)}")


@router.post("/quiz", response_model=ResourceQuizResponse)
async def generate_resource_quiz(
    payload: ResourceQuizRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await RAGService.generate_quiz(
            db=db,
            user_id=current_user.id,
            subject_id=payload.subject_id,
            topic_id=payload.topic_id,
            resource_ids=payload.resource_ids,
            focus_query=payload.focus_query,
            num_questions=payload.num_questions,
            difficulty=payload.difficulty,
            include_related_topics=payload.include_related_topics,
        )
        return ResourceQuizResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Resource quiz generation failed: {str(e)}")


@router.post("/reindex-all", response_model=ReindexAllResponse)
async def reindex_all_resources(
    background_tasks: BackgroundTasks,
    only_unindexed: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ResourceService(db)
    queued = await service.reindex_all(
        user_id=current_user.id,
        background_tasks=background_tasks,
        only_unindexed=only_unindexed,
    )
    return ReindexAllResponse(
        message=f"Queued {queued} resource(s) for indexing.",
        queued_count=queued,
    )


@router.post("/{resource_id}/reindex", response_model=ResourceUploadResponse)
async def reindex_resource(
    resource_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ResourceService(db)
    try:
        resource = await service.reindex_resource(
            resource_id=resource_id,
            user_id=current_user.id,
            background_tasks=background_tasks,
        )
        return ResourceUploadResponse(
            message="Resource re-indexing started in the background.",
            resource=ResourceResponse.model_validate(resource),
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/{resource_id}")
async def delete_resource(
    resource_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = ResourceService(db)
    try:
        await service.delete_resource(resource_id, current_user.id)
        await db.commit()
        return {"message": "Resource deleted successfully"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
