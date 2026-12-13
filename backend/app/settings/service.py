import os
from sqlalchemy.ext.asyncio import AsyncSession
from app.settings.repository import SettingsRepository
from app.settings.models import UserSettings
from app.settings.schemas import SettingsUpdate


class SettingsService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = SettingsRepository(db)

    async def get_settings(self, user_id: int) -> UserSettings:
        settings = await self.repo.find_by_user_id(user_id)
        if not settings:
            # Default to Gemini in normal runtime; keep mock in automated pytest runs
            default_provider = "mock" if os.getenv("PYTEST_CURRENT_TEST") else "gemini"
            default_model = "gpt-4o-mini" if default_provider == "mock" else "gemini-2.5-flash"
            settings = UserSettings(
                user_id=user_id,
                llm_provider=default_provider,
                model_name=default_model,
                ollama_url="http://127.0.0.1:11434"
            )
            settings = await self.repo.save(settings)
        return settings

    async def update_settings(self, user_id: int, data: SettingsUpdate) -> UserSettings:
        settings = await self.get_settings(user_id)
        update_data = data.model_dump(exclude_unset=True)
        return await self.repo.update(settings, **update_data)
