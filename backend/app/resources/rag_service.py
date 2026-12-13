import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.models.chat_response import ChatHistoryItem
from app.ai.orchestrator import AIOrchestrator
from app.ai.parsers.json_parser import parse_json_markdown
from app.ai.providers.provider import BaseLLMProvider
from app.ai.service import load_prompt_template
from app.resources.chunker import ChunkData, chunk_pages
from app.resources.models import Resource, ResourceChunk
from app.settings.service import SettingsService
from app.shared.logger import logger


@dataclass
class RetrievedChunk:
    resource_id: int
    title: str
    filename: str
    resource_type: str
    page_number: Optional[int]
    chunk_index: int
    content: str
    score: float
    retrieval_mode: str


_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could", "did", "do",
    "does", "for", "from", "had", "has", "have", "how", "i", "in", "is", "it",
    "its", "me", "my", "of", "on", "or", "our", "please", "tell", "that", "the",
    "their", "them", "these", "this", "to", "us", "was", "we", "were", "what",
    "when", "where", "which", "who", "why", "will", "with", "would", "you", "your",
    "about", "notes", "note", "document", "material", "materials", "pdf", "file",
    "say", "says", "said", "give", "list", "explain", "describe", "main", "key",
}


def _tokenize(text: str, drop_stopwords: bool = False) -> List[str]:
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    if drop_stopwords:
        return [t for t in tokens if t not in _STOP_WORDS]
    return tokens


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _bm25_scores(query_tokens: List[str], docs_tokens: List[List[str]], k1: float = 1.5, b: float = 0.75) -> List[float]:
    n_docs = len(docs_tokens)
    if n_docs == 0 or not query_tokens:
        return [0.0] * n_docs

    avgdl = sum(len(d) for d in docs_tokens) / max(1, n_docs)
    doc_freq: Dict[str, int] = Counter()
    term_counts: List[Counter] = []
    for tokens in docs_tokens:
        c = Counter(tokens)
        term_counts.append(c)
        for term in c.keys():
            doc_freq[term] += 1

    unique_q = list(dict.fromkeys(query_tokens))
    scores: List[float] = []
    for idx, tokens in enumerate(docs_tokens):
        dl = len(tokens)
        counts = term_counts[idx]
        s = 0.0
        for q in unique_q:
            tf = counts.get(q, 0)
            if tf == 0:
                continue
            df = doc_freq.get(q, 0)
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            denom = tf + k1 * (1.0 - b + b * (dl / max(1.0, avgdl)))
            s += idf * ((tf * (k1 + 1.0)) / denom)
        scores.append(s)
    return scores


class RAGService:
    @staticmethod
    async def index_resource(
        db: AsyncSession,
        resource: Resource,
        pages: List[Tuple[Optional[int], str]],
        provider: Optional[BaseLLMProvider] = None,
    ) -> int:
        """
        Chunk extracted resource pages, compute embeddings when supported, and store ResourceChunk rows.
        Existing chunks for the resource are replaced atomically.
        """
        await db.execute(delete(ResourceChunk).where(ResourceChunk.resource_id == resource.id))

        chunks: List[ChunkData] = chunk_pages(pages)
        if not chunks:
            resource.chunk_count = 0
            return 0

        vectors: Optional[List[List[float]]] = None
        embed_model: Optional[str] = None
        if provider is not None:
            embed_model = provider.embedding_model_name()
            if embed_model:
                try:
                    vectors = await provider.embed([c.content for c in chunks])
                except Exception as exc:
                    logger.warning(f"Embedding generation failed for resource {resource.id}; storing lexical chunks: {exc}")
                    vectors = None
                    embed_model = None

        for idx, chunk in enumerate(chunks):
            vec = vectors[idx] if vectors and idx < len(vectors) else None
            db.add(
                ResourceChunk(
                    resource_id=resource.id,
                    user_id=resource.user_id,
                    subject_id=resource.subject_id,
                    topic_id=resource.topic_id,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    content=chunk.content,
                    token_estimate=chunk.token_estimate,
                    embedding=vec,
                    embedding_model=embed_model if vec is not None else None,
                    embedding_dims=len(vec) if vec is not None else None,
                )
            )

        resource.chunk_count = len(chunks)
        await db.flush()
        return len(chunks)

    @staticmethod
    async def retrieve_chunks(
        db: AsyncSession,
        user_id: int,
        query: str,
        subject_id: Optional[int] = None,
        topic_id: Optional[int] = None,
        resource_ids: Optional[List[int]] = None,
        resource_type: Optional[str] = None,
        top_k: int = 5,
        provider: Optional[BaseLLMProvider] = None,
    ) -> Tuple[List[RetrievedChunk], str]:
        """
        Retrieve top-k relevant chunks strictly scoped to user_id using hybrid dense + BM25 scoring.
        Returns (chunks, retrieval_mode).
        """
        stmt = (
            select(ResourceChunk, Resource.title, Resource.filename, Resource.resource_type)
            .join(Resource, ResourceChunk.resource_id == Resource.id)
            .where(ResourceChunk.user_id == user_id)
        )
        if subject_id is not None:
            stmt = stmt.where(ResourceChunk.subject_id == subject_id)
        if topic_id is not None:
            stmt = stmt.where(ResourceChunk.topic_id == topic_id)
        if resource_ids:
            stmt = stmt.where(ResourceChunk.resource_id.in_(resource_ids))
        if resource_type:
            stmt = stmt.where(Resource.resource_type == resource_type)

        result = await db.execute(stmt)
        rows = result.all()
        if not rows:
            return [], "none"

        query_vec: Optional[List[float]] = None
        active_embed_model = provider.embedding_model_name() if provider else None
        if provider is not None and active_embed_model:
            try:
                embedded = await provider.embed([query])
                if embedded:
                    query_vec = embedded[0]
            except Exception as exc:
                logger.warning(f"Query embedding failed; falling back to BM25 lexical retrieval: {exc}")
                query_vec = None

        docs_tokens = [_tokenize(row.ResourceChunk.content) for row in rows]
        query_keywords = _tokenize(query, drop_stopwords=True)
        bm25_raw = _bm25_scores(query_keywords, docs_tokens)
        max_bm25 = max(bm25_raw) if bm25_raw else 0.0
        is_overview_query = len(query_keywords) == 0 or any(
            kw in {"summarize", "summary", "overview", "topics", "contents"} for kw in query_keywords
        )

        has_matching_dense = False
        dense_raw: List[Optional[float]] = []
        for row in rows:
            chunk = row.ResourceChunk
            if (
                query_vec is not None
                and isinstance(chunk.embedding, list)
                and len(chunk.embedding) == len(query_vec)
                and (not active_embed_model or chunk.embedding_model == active_embed_model)
            ):
                has_matching_dense = True
                # Clamp cosine similarity to [0, 1] for stable fusion
                sim = max(0.0, _cosine_similarity(query_vec, chunk.embedding))
                dense_raw.append(sim)
            else:
                dense_raw.append(None)

        retrieval_mode = "hybrid" if has_matching_dense else "lexical"

        scored: List[RetrievedChunk] = []
        for idx, row in enumerate(rows):
            chunk = row.ResourceChunk
            bm25_norm = (bm25_raw[idx] / max_bm25) if max_bm25 > 0.0 else 0.0
            dense_score = dense_raw[idx]

            if max_bm25 == 0.0 and is_overview_query:
                # Overview query with no keyword hits: favor early/introductory chunks
                lead_bonus = 1.0 / (1.0 + chunk.chunk_index)
                final_score = 0.7 * lead_bonus + 0.3 * (dense_score or 0.0)
            elif dense_score is not None:
                final_score = 0.65 * dense_score + 0.35 * bm25_norm
            else:
                final_score = bm25_norm

            scored.append(
                RetrievedChunk(
                    resource_id=chunk.resource_id,
                    title=row.title,
                    filename=row.filename,
                    resource_type=row.resource_type,
                    page_number=chunk.page_number,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    score=round(final_score, 4),
                    retrieval_mode=retrieval_mode,
                )
            )

        # Prefer chunk_index ascending on ties (so Page 1 / intro comes before later pages)
        scored.sort(key=lambda item: (item.score, -item.chunk_index), reverse=True)
        positive_hits = [s for s in scored if s.score > 0.0]
        selected = (positive_hits or scored)[: max(1, min(top_k, 15))]
        return selected, retrieval_mode

    @staticmethod
    async def ask(
        db: AsyncSession,
        user_id: int,
        query: str,
        history: Optional[List[ChatHistoryItem]] = None,
        subject_id: Optional[int] = None,
        topic_id: Optional[int] = None,
        resource_ids: Optional[List[int]] = None,
        resource_type: Optional[str] = None,
        top_k: int = 5,
    ) -> dict:
        settings_service = SettingsService(db)
        settings = await settings_service.get_settings(user_id)
        provider = AIOrchestrator.get_provider(
            provider_name=settings.llm_provider,
            model_name=settings.model_name,
            ollama_url=settings.ollama_url,
        )

        chunks, retrieval_mode = await RAGService.retrieve_chunks(
            db=db,
            user_id=user_id,
            query=query,
            subject_id=subject_id,
            topic_id=topic_id,
            resource_ids=resource_ids,
            resource_type=resource_type,
            top_k=top_k,
            provider=provider,
        )

        if not chunks:
            return {
                "answer": (
                    "I couldn't find any indexed study material chunks matching your selection. "
                    "Upload a PDF/text file or click Re-index on an existing material first."
                ),
                "citations": [],
                "retrieval_mode": "none",
                "provider": settings.llm_provider,
            }

        context_blocks: List[str] = []
        citations: List[dict] = []
        for idx, ch in enumerate(chunks, start=1):
            page_label = f", p. {ch.page_number}" if ch.page_number else ""
            context_blocks.append(f"[{idx}] {ch.title}{page_label}\n{ch.content}")
            clean_text = re.sub(r"\s*\|\s*", " — ", ch.content)
            clean_text = re.sub(r"\s+", " ", clean_text).strip()
            if len(clean_text) <= 280:
                excerpt = clean_text
            else:
                trimmed = clean_text[:280].rsplit(" ", 1)[0]
                excerpt = (trimmed or clean_text[:277]).rstrip(" ,;:-") + "..."
            citations.append(
                {
                    "index": idx,
                    "resource_id": ch.resource_id,
                    "title": ch.title,
                    "filename": ch.filename,
                    "page_number": ch.page_number,
                    "chunk_index": ch.chunk_index,
                    "score": ch.score,
                    "excerpt": excerpt,
                }
            )

        template = load_prompt_template("rag_qa.md")
        rag_user_prompt = template.format(
            query=query,
            context="\n\n".join(context_blocks),
        )

        messages: List[Dict[str, str]] = [
            {
                "role": "system",
                "content": (
                    "You are a grounded Academic Study Tutor answering from retrieved study material passages. "
                    "Cite supporting passages with [1], [2], etc."
                ),
            }
        ]
        if history:
            for item in history[-6:]:
                if item.role in ("user", "assistant") and item.content.strip():
                    messages.append({"role": item.role, "content": item.content})
        messages.append({"role": "user", "content": rag_user_prompt})

        answer = await provider.chat(messages)
        return {
            "answer": answer,
            "citations": citations,
            "retrieval_mode": retrieval_mode,
            "provider": settings.llm_provider,
        }

    @staticmethod
    async def generate_quiz(
        db: AsyncSession,
        user_id: int,
        subject_id: Optional[int] = None,
        topic_id: Optional[int] = None,
        resource_ids: Optional[List[int]] = None,
        focus_query: Optional[str] = None,
        num_questions: int = 5,
        difficulty: str = "mixed",
        include_related_topics: bool = False,
    ) -> dict:
        settings_service = SettingsService(db)
        settings = await settings_service.get_settings(user_id)
        provider = AIOrchestrator.get_provider(
            provider_name=settings.llm_provider,
            model_name=settings.model_name,
            ollama_url=settings.ollama_url,
        )

        target_k = min(10, max(6, num_questions * 2))
        selected_chunks: List[RetrievedChunk] = []

        if focus_query and focus_query.strip():
            selected_chunks, _ = await RAGService.retrieve_chunks(
                db=db,
                user_id=user_id,
                query=focus_query.strip(),
                subject_id=subject_id,
                topic_id=topic_id,
                resource_ids=resource_ids,
                top_k=target_k,
                provider=provider,
            )
        else:
            stmt = (
                select(ResourceChunk, Resource.title, Resource.filename, Resource.resource_type)
                .join(Resource, ResourceChunk.resource_id == Resource.id)
                .where(ResourceChunk.user_id == user_id)
                .order_by(ResourceChunk.resource_id.asc(), ResourceChunk.chunk_index.asc())
            )
            if subject_id is not None:
                stmt = stmt.where(ResourceChunk.subject_id == subject_id)
            if topic_id is not None:
                stmt = stmt.where(ResourceChunk.topic_id == topic_id)
            if resource_ids:
                stmt = stmt.where(ResourceChunk.resource_id.in_(resource_ids))

            rows = (await db.execute(stmt)).all()
            if rows:
                # Sample evenly across all scoped chunks for broad coverage
                if len(rows) <= target_k:
                    sampled = rows
                else:
                    step = len(rows) / target_k
                    sampled = [rows[int(i * step)] for i in range(target_k)]
                for row in sampled:
                    ch = row.ResourceChunk
                    selected_chunks.append(
                        RetrievedChunk(
                            resource_id=ch.resource_id,
                            title=row.title,
                            filename=row.filename,
                            resource_type=row.resource_type,
                            page_number=ch.page_number,
                            chunk_index=ch.chunk_index,
                            content=ch.content,
                            score=1.0,
                            retrieval_mode="sampled",
                        )
                    )

        if not selected_chunks:
            raise ValueError(
                "No indexed study material chunks found for the selected scope. "
                "Upload or re-index a material first."
            )

        context_blocks: List[str] = []
        citations_by_index: Dict[int, dict] = {}
        for idx, ch in enumerate(selected_chunks, start=1):
            page_label = f", p. {ch.page_number}" if ch.page_number else ""
            context_blocks.append(f"[{idx}] {ch.title}{page_label}\n{ch.content}")
            clean_text = re.sub(r"\s*\|\s*", " — ", ch.content)
            clean_text = re.sub(r"\s+", " ", clean_text).strip()
            if len(clean_text) <= 280:
                excerpt = clean_text
            else:
                trimmed = clean_text[:280].rsplit(" ", 1)[0]
                excerpt = (trimmed or clean_text[:277]).rstrip(" ,;:-") + "..."
            citations_by_index[idx] = {
                "index": idx,
                "resource_id": ch.resource_id,
                "title": ch.title,
                "filename": ch.filename,
                "page_number": ch.page_number,
                "chunk_index": ch.chunk_index,
                "score": ch.score,
                "excerpt": excerpt,
            }

        if include_related_topics:
            out_of_resource_instruction = (
                "Include related concepts beyond the uploaded text: generate ~60-70% of questions "
                "strictly from the Context Passages (source_scope='in_resource' with citation_index) "
                "and ~30-40% on closely related out-of-resource topics, prerequisites, or real-world "
                "extensions (source_scope='related_topic', citation_index=null)."
            )
        else:
            out_of_resource_instruction = (
                "Strictly ground EVERY question in the Context Passages only. "
                "Set source_scope='in_resource' and provide a valid citation_index for every question. "
                "Do NOT ask out-of-resource questions."
            )

        template = load_prompt_template("resource_quiz.md")
        prompt = template.format(
            num_questions=num_questions,
            difficulty=difficulty or "mixed",
            focus_topic=(focus_query or "").strip() or "Broad coverage across the provided passages",
            out_of_resource_instruction=out_of_resource_instruction,
            context="\n\n".join(context_blocks),
        )

        response_text = await provider.generate(prompt)
        parsed = parse_json_markdown(response_text)
        raw_questions = parsed.get("questions", []) if isinstance(parsed, dict) else []

        normalized_questions: List[dict] = []
        for q in raw_questions[:num_questions]:
            if not isinstance(q, dict):
                continue
            opts = [str(o) for o in (q.get("options") or [])][:4]
            if len(opts) < 2 or not q.get("question"):
                continue
            while len(opts) < 4:
                opts.append("None of the above")

            ans_idx = q.get("answer_index", 0)
            if not isinstance(ans_idx, int) or ans_idx < 0 or ans_idx >= len(opts):
                ans_idx = 0

            raw_scope = str(q.get("source_scope", "in_resource")).lower()
            scope = "related_topic" if (include_related_topics and raw_scope == "related_topic") else "in_resource"

            cit_obj = None
            if scope == "in_resource":
                raw_cit_idx = q.get("citation_index")
                if isinstance(raw_cit_idx, int) and raw_cit_idx in citations_by_index:
                    cit_obj = citations_by_index[raw_cit_idx]
                else:
                    cit_obj = citations_by_index.get(1)

            normalized_questions.append(
                {
                    "question": str(q["question"]).strip(),
                    "options": opts,
                    "answer_index": ans_idx,
                    "explanation": str(q.get("explanation") or "Review the cited passage for details.").strip(),
                    "source_scope": scope,
                    "topic_tag": str(q.get("topic_tag") or ("Related Concept" if scope == "related_topic" else "Study Material")).strip(),
                    "citation": cit_obj,
                }
            )

        return {
            "questions": normalized_questions,
            "provider": settings.llm_provider,
            "include_related_topics": include_related_topics,
        }
