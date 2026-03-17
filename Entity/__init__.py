from __future__ import annotations

__all__ = [
    "AppEntity",
    "ConfigLoader",
    "create_ai_function",
    "create_crawler",
    "create_onebot_bridge",
]


def __getattr__(name: str):
    if name == "AppEntity":
        from .app_entity import AppEntity

        return AppEntity
    if name == "ConfigLoader":
        from .config_loader import ConfigLoader

        return ConfigLoader
    if name in {"create_ai_function", "create_crawler", "create_onebot_bridge"}:
        from .factories import create_ai_function, create_crawler, create_onebot_bridge

        return {
            "create_ai_function": create_ai_function,
            "create_crawler": create_crawler,
            "create_onebot_bridge": create_onebot_bridge,
        }[name]
    raise AttributeError(f"module 'Entity' has no attribute {name!r}")
