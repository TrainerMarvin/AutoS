from __future__ import annotations

__all__ = [
    "AppEntity",
    "ConfigLoader",
    "create_ai_function",
    "create_article_scorer",
    "create_crawler",
    "create_onebot_bridge",
    "create_title_selector",
]


def __getattr__(name: str):
    if name == "AppEntity":
        from .app_entity import AppEntity

        return AppEntity
    if name == "ConfigLoader":
        from .config_loader import ConfigLoader

        return ConfigLoader
    if name in {
        "create_ai_function",
        "create_article_scorer",
        "create_crawler",
        "create_onebot_bridge",
        "create_title_selector",
    }:
        from .factories import (
            create_ai_function,
            create_article_scorer,
            create_crawler,
            create_onebot_bridge,
            create_title_selector,
        )

        return {
            "create_ai_function": create_ai_function,
            "create_article_scorer": create_article_scorer,
            "create_crawler": create_crawler,
            "create_onebot_bridge": create_onebot_bridge,
            "create_title_selector": create_title_selector,
        }[name]
    raise AttributeError(f"module 'Entity' has no attribute {name!r}")
