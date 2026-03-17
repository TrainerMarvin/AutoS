from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from Module.base import BaseComponent


class TitleSelectorInterface(BaseComponent, ABC):
    """Abstract interface for modules that select titles from a title list."""

    @abstractmethod
    def start(self, titles: list[Any]) -> list[Any]:
        """Accept a title list and return the selected title list."""
