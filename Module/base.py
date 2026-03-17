from __future__ import annotations

from abc import ABC
from typing import Any


class BaseComponent(ABC):
    """All project modules share the same minimal lifecycle contract."""

    def __init__(self, name: str, config: dict[str, Any] | None = None) -> None:
        self.name = name
        self.config = config or {}
        self.started = False

    def setup(self) -> None:
        """Prepare resources before the component starts serving traffic."""

    def start(self) -> None:
        self.setup()
        self.started = True

    def stop(self) -> None:
        self.started = False

    def update_config(self, **kwargs: Any) -> None:
        self.config.update(kwargs)
