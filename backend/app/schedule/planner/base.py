from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession


class PlannerStrategy(ABC):
    @abstractmethod
    async def generate_plan(
        self,
        db: AsyncSession,
        user_id: int,
        exam_id: int,
        target_days: Optional[int] = None
    ) -> Dict[str, Any]:
        """Generate a multi-day revision plan for an exam."""
        pass
