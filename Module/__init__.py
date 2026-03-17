from __future__ import annotations

from .base import BaseComponent

__all__ = ["BaseComponent", "DeepSeekTitleSelector"]


def __getattr__(name: str):
    if name == "DeepSeekTitleSelector":
        from .deep_seek_title_selector import DeepSeekTitleSelector

        return DeepSeekTitleSelector
    raise AttributeError(f"module 'Module' has no attribute {name!r}")
