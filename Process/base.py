from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from Module.base import BaseComponent


class BaseProcess(BaseComponent, ABC):
    """Base contract for business workflow processors."""

    @abstractmethod
    def run(self, payload: Any, **kwargs: Any) -> Any:
        """Run one processing cycle."""

    def stop(self) -> None:
        super().stop()
