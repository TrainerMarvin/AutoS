from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class ConfigLoader:
    """Load and query project configuration from config.json."""

    def __init__(self, path: str | Path = "config.json") -> None:
        self.path = Path(path)
        self._config: dict[str, Any] | None = None

    def load(self, refresh: bool = False) -> dict[str, Any]:
        if self._config is None or refresh:
            if not self.path.exists():
                raise FileNotFoundError(f"Config file not found: {self.path}")
            self._config = json.loads(self.path.read_text(encoding="utf-8"))
        return self._config

    def get_config(self) -> dict[str, Any]:
        return self.load()

    def get_onebot_bridge_config(self) -> dict[str, Any]:
        config = self.load().get("onebot_bridge")
        if not isinstance(config, dict):
            raise ValueError("Missing onebot_bridge configuration.")
        return config

    def get_ai_function_config(
        self,
        name: str | None = None,
        prompt_name: str | None = None,
    ) -> dict[str, Any]:
        section = self.load().get("ai_function")
        if not isinstance(section, dict):
            raise ValueError("Missing ai_function configuration.")

        apis = section.get("apis")
        if not isinstance(apis, dict) or not apis:
            raise ValueError("Missing ai_function.apis configuration.")

        target_name = name or section.get("default_api")
        if not target_name:
            raise ValueError("Missing ai_function.default_api configuration.")

        config = apis.get(target_name)
        if not isinstance(config, dict):
            raise KeyError(f"AI function config not found: {target_name}")

        resolved = dict(config)
        resolved_prompt_name = prompt_name or resolved.get("prompt_name") or section.get("default_prompt")
        if resolved_prompt_name:
            resolved["prompt_name"] = str(resolved_prompt_name)
            resolved["system_prompt"] = self.get_ai_prompt(str(resolved_prompt_name))
        resolved.setdefault("instance_name", target_name)
        return resolved

    def get_ai_prompt(self, name: str | None = None) -> str:
        section = self.load().get("ai_function")
        if not isinstance(section, dict):
            raise ValueError("Missing ai_function configuration.")

        prompts = section.get("prompts")
        if not isinstance(prompts, dict) or not prompts:
            raise ValueError("Missing ai_function.prompts configuration.")

        target_name = name or section.get("default_prompt")
        if not target_name:
            raise ValueError("Missing ai_function.default_prompt configuration.")

        prompt = prompts.get(target_name)
        if not isinstance(prompt, str):
            raise KeyError(f"AI prompt config not found: {target_name}")
        return prompt

    def get_crawling_config(self, name: str | None = None) -> dict[str, Any]:
        section = self.load().get("crawling")
        if not isinstance(section, dict):
            raise ValueError("Missing crawling configuration.")

        platforms = section.get("platforms")
        if not isinstance(platforms, dict) or not platforms:
            raise ValueError("Missing crawling.platforms configuration.")

        target_name = name or section.get("default_platform")
        if not target_name:
            raise ValueError("Missing crawling.default_platform configuration.")

        config = platforms.get(target_name)
        if not isinstance(config, dict):
            raise KeyError(f"Crawling config not found: {target_name}")

        resolved = dict(config)
        resolved.setdefault("instance_name", target_name)
        return resolved

    def get_module_config(
        self,
        module_name: str,
        provider: str | None = None,
        ai_function_name: str | None = None,
    ) -> dict[str, Any]:
        section = self.load().get("module")
        if not isinstance(section, dict):
            raise ValueError("Missing module configuration.")

        module_config = section.get(module_name)
        if not isinstance(module_config, dict):
            raise KeyError(f"Module config not found: {module_name}")

        providers = module_config.get("providers")
        if not isinstance(providers, dict) or not providers:
            raise ValueError(f"Missing module.{module_name}.providers configuration.")

        resolved_provider = provider or module_config.get("default_provider")
        if not resolved_provider or str(resolved_provider) == "follow_default_ai":
            ai_config = self.get_ai_function_config(ai_function_name)
            resolved_provider = ai_config.get("provider")

        if not resolved_provider:
            raise ValueError(f"Unable to resolve provider for module: {module_name}")

        provider_name = str(resolved_provider)
        provider_config = providers.get(provider_name)
        if not isinstance(provider_config, dict):
            raise KeyError(f"Module provider config not found: {module_name}.{provider_name}")

        resolved = {
            key: value
            for key, value in module_config.items()
            if key not in {"providers", "default_provider"}
        }
        resolved.update(provider_config)
        resolved.setdefault("module_name", module_name)
        resolved.setdefault("provider", provider_name)
        resolved.setdefault("instance_name", f"{module_name}_{provider_name}")
        return resolved

    def list_ai_function_configs(self, enabled_only: bool = False) -> dict[str, dict[str, Any]]:
        section = self.load().get("ai_function", {})
        apis = section.get("apis", {})
        if not isinstance(apis, dict):
            return {}
        items = self._filter_enabled(apis, enabled_only=enabled_only)
        default_prompt = section.get("default_prompt")
        prompts = section.get("prompts", {})
        for config in items.values():
            prompt_name = config.get("prompt_name") or default_prompt
            if prompt_name:
                config["prompt_name"] = str(prompt_name)
                prompt = prompts.get(prompt_name)
                if isinstance(prompt, str):
                    config["system_prompt"] = prompt
        return items

    def list_ai_prompts(self) -> dict[str, str]:
        section = self.load().get("ai_function", {})
        prompts = section.get("prompts", {})
        if not isinstance(prompts, dict):
            return {}
        return {name: value for name, value in prompts.items() if isinstance(value, str)}

    def list_crawling_configs(self, enabled_only: bool = False) -> dict[str, dict[str, Any]]:
        section = self.load().get("crawling", {})
        platforms = section.get("platforms", {})
        if not isinstance(platforms, dict):
            return {}
        return self._filter_enabled(platforms, enabled_only=enabled_only)

    @staticmethod
    def _filter_enabled(
        values: dict[str, Any],
        enabled_only: bool = False,
    ) -> dict[str, dict[str, Any]]:
        items: dict[str, dict[str, Any]] = {}
        for name, config in values.items():
            if not isinstance(config, dict):
                continue
            if enabled_only and not bool(config.get("enabled", False)):
                continue
            resolved = dict(config)
            resolved.setdefault("instance_name", name)
            items[name] = resolved
        return items
