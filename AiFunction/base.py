from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from Module.base import BaseComponent


class BaseAiFunction(BaseComponent, ABC):
    """Base contract for AI capability modules."""

    def build_payload(self, content: str, **kwargs: Any) -> dict[str, Any]:
        payload = {"content": content}
        payload.update(kwargs)
        return payload

    @abstractmethod
    def run(self, content: str, **kwargs: Any) -> Any:
        """Execute one AI task and return the processed result."""
