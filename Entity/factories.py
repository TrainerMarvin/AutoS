from __future__ import annotations

from typing import Any

from AiFunction import DeepSeekAiFunction
from Crawling import ZhihuCrawler
from OneBotBridge import OneBotV11Bridge

AI_FUNCTION_REGISTRY = {
    "DeepSeekAiFunction": DeepSeekAiFunction,
}

CRAWLER_REGISTRY = {
    "ZhihuCrawler": ZhihuCrawler,
}

ONEBOT_BRIDGE_REGISTRY = {
    "OneBotV11Bridge": OneBotV11Bridge,
}


def create_ai_function(config: dict[str, Any]) -> Any:
    return _create_instance(AI_FUNCTION_REGISTRY, config, default_name="ai_function")


def create_crawler(config: dict[str, Any]) -> Any:
    return _create_instance(CRAWLER_REGISTRY, config, default_name="crawler")


def create_onebot_bridge(config: dict[str, Any]) -> Any:
    return _create_instance(ONEBOT_BRIDGE_REGISTRY, config, default_name="onebot_bridge")


def create_title_selector(config: dict[str, Any]) -> Any:
    from Module import DeepSeekTitleSelector

    registry = {
        "DeepSeekTitleSelector": DeepSeekTitleSelector,
    }
    return _create_instance(registry, config, default_name="title_selector")


def create_article_scorer(config: dict[str, Any]) -> Any:
    from Module import DeepSeekArticleScorer

    registry = {
        "DeepSeekArticleScorer": DeepSeekArticleScorer,
    }
    return _create_instance(registry, config, default_name="article_scorer")


def _create_instance(registry: dict[str, type], config: dict[str, Any], default_name: str) -> Any:
    adapter = config.get("adapter")
    if not adapter:
        raise ValueError("Missing adapter in configuration.")

    cls = registry.get(str(adapter))
    if cls is None:
        raise KeyError(f"Unsupported adapter: {adapter}")

    instance_name = str(config.get("instance_name") or config.get("name") or default_name)
    instance_config = dict(config)
    instance_config.pop("instance_name", None)
    return cls(name=instance_name, config=instance_config)
