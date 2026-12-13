import os
from typing import Optional
from datetime import datetime, timezone
from fastapi import BackgroundTasks
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.resources.models import Resource, ResourceChunk
from app.resources.repository import ResourceRepository
from app.resources.chunker import extract_pages
from app.resources.rag_service import RAGService
from app.settings.service import SettingsService
from app.ai.service import AIService, load_prompt_template
from app.ai.parsers.json_parser import parse_json_markdown

UPLOAD_DIR = "./uploads"


class ResourceService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = ResourceRepository(db)

    async def list_resources(self, user_id: int):
        return await self.repo.find_all_by_user(user_id)

    async def get_resource(self, resource_id: int):
        return await self.repo.find_by_id(resource_id)

    async def delete_resource(self, resource_id: int, user_id: int):
        resource = await self.repo.find_by_id(resource_id)
        if not resource or resource.user_id != user_id:
            raise ValueError("Resource not found")

        # Remove physical file
        file_path = os.path.join(UPLOAD_DIR, resource.filename)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass

        await self.db.execute(delete(ResourceChunk).where(ResourceChunk.resource_id == resource.id))
        await self.repo.delete(resource)
        return True

    async def upload_resource(
        self,
        user_id: int,
        title: str,
        filename: str,
        content_type: str,
        file_content: bytes,
        subject_id: Optional[int],
        topic_id: Optional[int],
        background_tasks: BackgroundTasks,
    ) -> Resource:
        os.makedirs(UPLOAD_DIR, exist_ok=True)

        # Avoid filename collisions by prefixing with timestamp
        timestamp = int(datetime.now(timezone.utc).timestamp())
        safe_filename = f"{timestamp}_{filename}"
        file_path = os.path.join(UPLOAD_DIR, safe_filename)

        # 1. Save file to disk
        with open(file_path, "wb") as f:
            f.write(file_content)

        # 2. Save metadata in DB
        resource = Resource(
            user_id=user_id,
            subject_id=subject_id,
            topic_id=topic_id,
            title=title,
            filename=safe_filename,
            content_type=content_type,
            resource_type="NOTE",
            embedding_status="pending",
        )
        resource = await self.repo.save(resource)

        # Commit to save DB immediately
        await self.db.commit()

        # 3. Schedule background processing for text extraction and AI analysis
        background_tasks.add_task(self.process_resource_ai, resource.id, file_path)

        return resource

    async def process_resource_ai(self, resource_id: int, file_path: str, db: Optional[AsyncSession] = None):
        if db is not None:
            await self._process_resource_ai_with_db(resource_id, file_path, db)
        else:
            from app.shared.database import SessionLocal
            async with SessionLocal() as new_db:
                await self._process_resource_ai_with_db(resource_id, file_path, new_db)

    async def _process_resource_ai_with_db(self, resource_id: int, file_path: str, db: AsyncSession):
        repo = ResourceRepository(db)
        resource = await repo.find_by_id(resource_id)
        if not resource:
            return

        try:
            # 1. Extract Text (preserving page numbers for PDFs)
            if os.path.exists(file_path):
                pages = extract_pages(file_path, resource.content_type)
            elif resource.extracted_text and resource.extracted_text != "No readable text found.":
                pages = [(None, resource.extracted_text)]
            else:
                pages = []

            extracted_text = "\n".join(text for _, text in pages if text)
            resource.extracted_text = extracted_text or "No readable text found."

            # 2. Load AI settings & provider
            settings_service = SettingsService(db)
            settings = await settings_service.get_settings(resource.user_id)
            ai_service = AIService(settings)

            # 3. Summarize content (skip re-summarizing if already present and valid during reindex? Always refresh for consistency)
            truncated_text = extracted_text[:12000]
            template = load_prompt_template("summarizer.md")
            prompt = template.format(text=truncated_text)

            response_text = await ai_service.provider.generate(prompt)
            parsed_data = parse_json_markdown(response_text)

            title = parsed_data.get("title", "Summary")
            summary_para = parsed_data.get("summary", "")
            concepts = parsed_data.get("key_concepts", [])
            formulas = parsed_data.get("formulas", [])

            formatted_summary = f"### {title}\n\n{summary_para}\n\n"
            if concepts:
                formatted_summary += "#### Key Concepts\n"
                for c in concepts:
                    formatted_summary += f"- {c}\n"
                formatted_summary += "\n"
            if formulas:
                formatted_summary += "#### Formulas & Core Laws\n"
                for f_item in formulas:
                    formatted_summary += f"- {f_item}\n"

            resource.summary = formatted_summary

            # 4. Chunk & index embeddings for RAG retrieval
            if pages:
                await RAGService.index_resource(db, resource, pages, ai_service.provider)
            else:
                resource.chunk_count = 0

            resource.embedding_status = "processed"
            resource.processed_at = datetime.now(timezone.utc)

        except Exception as e:
            resource.embedding_status = "failed"
            resource.summary = f"Processing failed: {str(e)}"

        await repo.save(resource)
        await db.commit()

    async def reindex_resource(
        self,
        resource_id: int,
        user_id: int,
        background_tasks: Optional[BackgroundTasks] = None,
    ) -> Resource:
        resource = await self.repo.find_by_id(resource_id)
        if not resource or resource.user_id != user_id:
            raise ValueError("Resource not found")

        file_path = os.path.join(UPLOAD_DIR, resource.filename)
        if not os.path.exists(file_path) and (
            not resource.extracted_text or resource.extracted_text == "No readable text found."
        ):
            raise ValueError("Source file is missing and no extracted text is stored")

        resource.embedding_status = "pending"
        await self.repo.save(resource)
        await self.db.commit()

        if background_tasks is not None:
            background_tasks.add_task(self.process_resource_ai, resource.id, file_path)
        else:
            await self.process_resource_ai(resource.id, file_path, db=self.db)
            resource = await self.repo.find_by_id(resource_id) or resource

        return resource

    async def reindex_all(
        self,
        user_id: int,
        background_tasks: BackgroundTasks,
        only_unindexed: bool = False,
    ) -> int:
        resources = await self.repo.find_all_by_user(user_id)
        count = 0
        for res in resources:
            if only_unindexed and (res.chunk_count or 0) > 0 and res.embedding_status == "processed":
                continue
            file_path = os.path.join(UPLOAD_DIR, res.filename)
            if not os.path.exists(file_path) and (
                not res.extracted_text or res.extracted_text == "No readable text found."
            ):
                continue
            res.embedding_status = "pending"
            await self.repo.save(res)
            background_tasks.add_task(self.process_resource_ai, res.id, file_path)
            count += 1
        await self.db.commit()
        return count

