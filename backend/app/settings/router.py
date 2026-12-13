import os
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.shared.dependencies import get_db, get_current_user
from app.shared.config import get_settings as get_app_config
from app.auth.models import User
from app.settings.service import SettingsService
from app.settings.schemas import SettingsResponse, SettingsUpdate

router = APIRouter(prefix="/settings", tags=["Settings"])


def _to_settings_response(settings) -> SettingsResponse:
    cfg = get_app_config()
    resp = SettingsResponse.model_validate(settings)
    resp.gemini_configured = bool(cfg.GEMINI_API_KEY or cfg.GOOGLE_API_KEY or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    resp.openai_configured = bool(cfg.OPENAI_API_KEY or os.getenv("OPENAI_API_KEY"))
    resp.anthropic_configured = bool(cfg.ANTHROPIC_API_KEY or os.getenv("ANTHROPIC_API_KEY"))
    return resp


@router.get("", response_model=SettingsResponse)
async def get_settings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = SettingsService(db)
    settings = await service.get_settings(current_user.id)
    return _to_settings_response(settings)


@router.put("", response_model=SettingsResponse)
async def update_settings(
    data: SettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = SettingsService(db)
    settings = await service.update_settings(current_user.id, data)
    return _to_settings_response(settings)
