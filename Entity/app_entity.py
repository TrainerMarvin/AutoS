from __future__ import annotations

from pathlib import Path
from typing import Any

from Entity.config_loader import ConfigLoader
from Entity.factories import (
    create_ai_function,
    create_article_scorer,
    create_crawler,
    create_onebot_bridge,
    create_title_selector,
)


class AppEntity:
    """Container for config-backed runtime instances."""

    def __init__(self, config_path: str | Path = "config.json") -> None:
        self.config_loader = ConfigLoader(config_path)
        self._onebot_bridge: Any | None = None
        self._ai_functions: dict[str, Any] = {}
        self._crawlers: dict[str, Any] = {}

    def get_onebot_bridge(self) -> Any:
        if self._onebot_bridge is None:
            config = self.config_loader.get_onebot_bridge_config()
            self._onebot_bridge = create_onebot_bridge(config)
        return self._onebot_bridge

    def get_ai_function(self, name: str | None = None, prompt_name: str | None = None) -> Any:
        config = self.config_loader.get_ai_function_config(name, prompt_name=prompt_name)
        instance_name = str(config["instance_name"])
        resolved_prompt_name = str(config.get("prompt_name", "default"))
        cache_key = f"{instance_name}::{resolved_prompt_name}"
        if cache_key not in self._ai_functions:
            self._ai_functions[cache_key] = create_ai_function(config)
        return self._ai_functions[cache_key]

    def get_crawler(self, name: str | None = None) -> Any:
        config = self.config_loader.get_crawling_config(name)
        instance_name = str(config["instance_name"])
        if instance_name not in self._crawlers:
            self._crawlers[instance_name] = create_crawler(config)
        return self._crawlers[instance_name]

    def get_title_selector(
        self,
        provider: str | None = None,
        ai_function_name: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> Any:
        resolved_config = self._build_module_config(
            module_name="title_selector",
            provider=provider,
            ai_function_name=ai_function_name,
            config=config,
        )
        return create_title_selector(resolved_config)

    def get_article_scorer(
        self,
        provider: str | None = None,
        ai_function_name: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> Any:
        resolved_config = self._build_module_config(
            module_name="article_scorer",
            provider=provider,
            ai_function_name=ai_function_name,
            config=config,
        )
        return create_article_scorer(resolved_config)

    def list_ai_functions(self, enabled_only: bool = False) -> dict[str, Any]:
        instances: dict[str, Any] = {}
        for name in self.config_loader.list_ai_function_configs(enabled_only=enabled_only):
            instances[name] = self.get_ai_function(name)
        return instances

    def list_ai_prompts(self) -> dict[str, str]:
        return self.config_loader.list_ai_prompts()

    def list_crawlers(self, enabled_only: bool = False) -> dict[str, Any]:
        instances: dict[str, Any] = {}
        for name in self.config_loader.list_crawling_configs(enabled_only=enabled_only):
            instances[name] = self.get_crawler(name)
        return instances

    def _build_module_config(
        self,
        module_name: str,
        provider: str | None = None,
        ai_function_name: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        runtime_config = dict(config or {})
        resolved_ai_name = str(
            ai_function_name
            or runtime_config.get("ai_function_name")
            or self.config_loader.get_ai_function_config().get("instance_name")
        )
        resolved_provider = provider or runtime_config.get("provider")

        resolved_config = self.config_loader.get_module_config(
            module_name,
            provider=resolved_provider,
            ai_function_name=resolved_ai_name,
        )
        resolved_config.setdefault("config_path", str(self.config_loader.path))
        resolved_config.setdefault("ai_function_name", resolved_ai_name)
        resolved_config.update(runtime_config)
        resolved_config.setdefault("config_path", str(self.config_loader.path))
        resolved_config.setdefault("ai_function_name", resolved_ai_name)
        return resolved_config
