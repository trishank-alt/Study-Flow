from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime
from typing import Optional, Dict, Any, List
from app.ai.models.chat_response import ChatHistoryItem


class ResourceResponse(BaseModel):
    id: int
    user_id: int
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    exam_id: Optional[int] = None
    title: str
    filename: str
    content_type: str
    resource_type: str
    summary: Optional[str] = None
    analysis: Optional[Dict[str, Any]] = None
    embedding_status: Optional[str] = None
    chunk_count: int = 0
    processed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ResourceUploadResponse(BaseModel):
    message: str
    resource: ResourceResponse


class ResourceAskRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    history: List[ChatHistoryItem] = Field(default_factory=list)
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    resource_ids: Optional[List[int]] = None
    resource_type: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=15)


class ResourceCitation(BaseModel):
    index: int
    resource_id: int
    title: str
    filename: str
    page_number: Optional[int] = None
    chunk_index: int
    score: float
    excerpt: str


class ResourceAskResponse(BaseModel):
    answer: str
    citations: List[ResourceCitation]
    retrieval_mode: str
    provider: Optional[str] = None


class ReindexAllResponse(BaseModel):
    message: str
    queued_count: int


class ResourceQuizRequest(BaseModel):
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    resource_ids: Optional[List[int]] = None
    focus_query: Optional[str] = Field(default=None, max_length=500)
    num_questions: int = Field(default=5, ge=1, le=10)
    difficulty: str = Field(default="mixed")
    include_related_topics: bool = False


class ResourceQuizQuestion(BaseModel):
    question: str
    options: List[str]
    answer_index: int
    explanation: str
    source_scope: str = "in_resource"
    topic_tag: Optional[str] = None
    citation: Optional[ResourceCitation] = None


class ResourceQuizResponse(BaseModel):
    questions: List[ResourceQuizQuestion]
    provider: Optional[str] = None
    include_related_topics: bool = False
