from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from Module.base import BaseComponent


class BaseOneBotBridge(BaseComponent, ABC):
    """Base contract for adapters that talk to the OneBot ecosystem."""

    @abstractmethod
    def normalize_event(self, event: dict[str, Any]) -> dict[str, Any]:
        """Normalize upstream OneBot payloads into internal format."""

    @abstractmethod
    def handle_event(self, event: dict[str, Any]) -> Any:
        """Handle a normalized event."""

    @abstractmethod
    def receive_event(self, event: dict[str, Any], **kwargs: Any) -> Any:
        """Receive one upstream event and dispatch it internally."""

    @abstractmethod
    def send_message(self, target_id: str | int, message: str, **kwargs: Any) -> Any:
        """Send a message back through the bridge."""
