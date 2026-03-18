from __future__ import annotations

from abc import ABC, abstractmethod

from Module.base import BaseComponent


class ArticleScorerInterface(BaseComponent, ABC):
    """Abstract interface for modules that score one article."""

    @abstractmethod
    def start(self, article: str) -> float:
        """Accept one article and return a score."""
