from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from Module.base import BaseComponent


class BaseCrawler(BaseComponent, ABC):
    """Base contract for all crawling implementations."""

    @abstractmethod
    def fetch(self, target: str, **kwargs: Any) -> Any:
        """Fetch raw content from the given target."""

    @abstractmethod
    def parse(self, raw_content: Any, **kwargs: Any) -> Any:
        """Convert raw content into structured data."""

    def crawl(self, target: str, **kwargs: Any) -> Any:
        raw_content = self.fetch(target, **kwargs)
        return self.parse(raw_content, **kwargs)
