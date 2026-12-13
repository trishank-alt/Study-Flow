import asyncio
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.schemas import UserCreate
from app.auth.service import AuthService
from app.resources.chunker import chunk_pages
from app.resources.models import ResourceChunk
from app.resources.rag_service import RAGService
from app.resources.service import ResourceService
from app.subjects.schemas import SubjectCreate
from app.subjects.service import SubjectService
from main import app
from tests.conftest import setup_test_db, teardown_test_db


def test_chunk_pages_preserves_pages_and_boundaries():
    pages = [
        (1, "Binary search halves the sorted search space on every step. Its time complexity is O(log n)."),
        (2, "Dynamic programming stores solutions to overlapping subproblems. Memoization avoids recomputation."),
    ]
    chunks = chunk_pages(pages, target_chars=70, overlap_chars=20)
    assert len(chunks) >= 2
    assert chunks[0].page_number == 1
    assert any(c.page_number == 2 for c in chunks)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_rag_indexing_retrieval_isolation_and_cascade_delete():
    async def run():
        engine, Session = await setup_test_db()
        async with Session() as db:
            auth = AuthService(db)
            user_a = await auth.register_user(UserCreate(email="rag_a@example.com", password="password123"))
            user_b = await auth.register_user(UserCreate(email="rag_b@example.com", password="password123"))

            subj_svc = SubjectService(db)
            subj_algo = await subj_svc.create_subject(user_a.id, SubjectCreate(name="Algorithms"))
            subj_os = await subj_svc.create_subject(user_a.id, SubjectCreate(name="Operating Systems"))

            res_svc = ResourceService(db)
            bg = BackgroundTasks()

            res_algo = await res_svc.upload_resource(
                user_id=user_a.id,
                title="Graph Algorithms Notes",
                filename="rag_algo.txt",
                content_type="text/plain",
                file_content=(
                    b"Dijkstra's shortest path algorithm uses a priority queue (min-heap) "
                    b"to find minimum-weight paths in graphs with non-negative edge weights."
                ),
                subject_id=subj_algo.id,
                topic_id=None,
                background_tasks=bg,
            )
            await res_svc.process_resource_ai(res_algo.id, f"./uploads/{res_algo.filename}", db=db)

            res_os = await res_svc.upload_resource(
                user_id=user_a.id,
                title="Virtual Memory Notes",
                filename="rag_os.txt",
                content_type="text/plain",
                file_content=(
                    b"Page replacement policies such as Least Recently Used (LRU) evict "
                    b"pages that have not been accessed for the longest duration."
                ),
                subject_id=subj_os.id,
                topic_id=None,
                background_tasks=bg,
            )
            await res_svc.process_resource_ai(res_os.id, f"./uploads/{res_os.filename}", db=db)

            # Verify chunks and embeddings persisted
            updated_algo = await res_svc.get_resource(res_algo.id)
            assert updated_algo.embedding_status == "processed"
            assert updated_algo.chunk_count >= 1

            # Ask across all user A resources
            answer_all = await RAGService.ask(
                db=db,
                user_id=user_a.id,
                query="Which data structure does Dijkstra use?",
            )
            assert answer_all["retrieval_mode"] == "hybrid"
            assert answer_all["provider"] == "mock"
            assert len(answer_all["citations"]) >= 1
            assert answer_all["citations"][0]["resource_id"] == res_algo.id
            assert "[1]" in answer_all["answer"]
            assert "priority queue" in answer_all["answer"]

            # Overview query should still return grounded content, not just citation headers
            answer_overview = await RAGService.ask(
                db=db,
                user_id=user_a.id,
                query="Can you tell me what the notes are about?",
                resource_ids=[res_algo.id],
            )
            assert "Dijkstra" in answer_overview["answer"]

            # Subject scoping returns only OS material
            answer_os = await RAGService.ask(
                db=db,
                user_id=user_a.id,
                query="What does LRU evict?",
                subject_id=subj_os.id,
            )
            assert all(c["resource_id"] == res_os.id for c in answer_os["citations"])

            # User B isolation: must not see User A's chunks
            answer_b = await RAGService.ask(
                db=db,
                user_id=user_b.id,
                query="Dijkstra shortest path",
            )
            assert answer_b["citations"] == []
            assert answer_b["retrieval_mode"] == "none"

            # Re-index keeps chunk count accurate without duplicates
            await res_svc.reindex_resource(res_algo.id, user_a.id)
            chunk_rows = (
                await db.execute(select(ResourceChunk).where(ResourceChunk.resource_id == res_algo.id))
            ).scalars().all()
            assert len(chunk_rows) == (await res_svc.get_resource(res_algo.id)).chunk_count

            # Lexical fallback when embedding vector is cleared
            for c in chunk_rows:
                c.embedding = None
            await db.flush()
            lexical_hits, mode = await RAGService.retrieve_chunks(
                db=db,
                user_id=user_a.id,
                query="priority queue min-heap",
                resource_ids=[res_algo.id],
                provider=None,
            )
            assert mode == "lexical"
            assert len(lexical_hits) == 1
            assert "Dijkstra" in lexical_hits[0].content

            # Clean up resources & verify cascade deletes chunks
            await res_svc.delete_resource(res_algo.id, user_a.id)
            await res_svc.delete_resource(res_os.id, user_a.id)
            await db.commit()
            remaining_chunks = (
                await db.execute(select(ResourceChunk).where(ResourceChunk.user_id == user_a.id))
            ).scalars().all()
            assert remaining_chunks == []

        await teardown_test_db(engine)

    asyncio.run(run())


def test_gemini_provider_joins_multipart_and_skips_thought(monkeypatch):
    from app.ai.providers.gemini_provider import GeminiProvider
    import httpx

    class FakeResponse:
        is_error = False
        status_code = 200

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"thought": True, "text": "Internal reasoning..."},
                                {"text": "Based on the notes, "},
                                {"text": "KillSwitch is a circuit breaker [1]."},
                            ]
                        }
                    }
                ]
            }

    async def fake_post(self, url, json=None, timeout=None):
        return FakeResponse()

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    provider = GeminiProvider(model_name="gemini-2.5-flash", api_key="test-key")
    reply = asyncio.run(provider.chat([{"role": "user", "content": "What is KillSwitch?"}]))
    assert reply == "Based on the notes, KillSwitch is a circuit breaker [1]."


def test_rag_api_endpoints():
    with TestClient(app) as client:
        reg = client.post(
            "/api/auth/register",
            json={"email": "rag_api@example.com", "password": "password123"},
        )
        if reg.status_code == 200:
            token = reg.json()["access_token"]
        else:
            login = client.post(
                "/api/auth/login",
                json={"email": "rag_api@example.com", "password": "password123"},
            )
            assert login.status_code == 200
            token = login.json()["access_token"]

        headers = {"Authorization": f"Bearer {token}"}

        upload = client.post(
            "/api/resources",
            headers=headers,
            data={"title": "RMMM Risk Notes"},
            files={
                "file": (
                    "rmmm.txt",
                    b"Risk Mitigation, Monitoring, and Management (RMMM) plans document proactive risk strategies.",
                    "text/plain",
                )
            },
        )
        assert upload.status_code == 200
        res_data = upload.json()["resource"]
        res_id = res_data["id"]

        try:
            ask = client.post(
                "/api/resources/ask",
                headers=headers,
                json={"query": "What does RMMM stand for?", "resource_ids": [res_id]},
            )
            assert ask.status_code == 200
            body = ask.json()
            assert len(body["citations"]) >= 1
            assert body["citations"][0]["resource_id"] == res_id

            reindex = client.post(f"/api/resources/{res_id}/reindex", headers=headers)
            assert reindex.status_code == 200

            reindex_all = client.post("/api/resources/reindex-all?only_unindexed=true", headers=headers)
            assert reindex_all.status_code == 200
            assert "queued_count" in reindex_all.json()

            # Resource-grounded quiz (strictly in_resource)
            quiz_strict = client.post(
                "/api/resources/quiz",
                headers=headers,
                json={
                    "resource_ids": [res_id],
                    "num_questions": 3,
                    "difficulty": "medium",
                    "include_related_topics": False,
                },
            )
            assert quiz_strict.status_code == 200
            strict_body = quiz_strict.json()
            assert len(strict_body["questions"]) >= 1
            assert all(q["source_scope"] == "in_resource" for q in strict_body["questions"])
            assert all(q["citation"] is not None and q["citation"]["resource_id"] == res_id for q in strict_body["questions"])

            # Resource quiz with optional related out-of-resource topics enabled
            quiz_related = client.post(
                "/api/resources/quiz",
                headers=headers,
                json={
                    "resource_ids": [res_id],
                    "num_questions": 3,
                    "include_related_topics": True,
                },
            )
            assert quiz_related.status_code == 200
            related_body = quiz_related.json()
            assert related_body["include_related_topics"] is True
            scopes = {q["source_scope"] for q in related_body["questions"]}
            assert "in_resource" in scopes
            assert "related_topic" in scopes
        finally:
            client.delete(f"/api/resources/{res_id}", headers=headers)
