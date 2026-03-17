from __future__ import annotations

from typing import Any

from Entity import AppEntity
from Module import DeepSeekTitleSelector
from Module.Interface import TitleSelectorInterface
from Process.base import BaseProcess


class ZhiHuSProcess(BaseProcess):
    """Fetch Zhihu titles and pass them through the configured title selector."""

    def __init__(self, name: str = "zhihus_process", config: dict[str, Any] | None = None) -> None:
        super().__init__(name=name, config=config)
        self.configPath = str(self.config.get("config_path", "config.json"))
        self.crawlerName = self.config.get("crawler_name")
        self.searchLimit = int(self.config.get("search_limit", 10))
        self.topK = int(self.config.get("top_k", 3))
        self.titleSelectorConfig = dict(self.config.get("title_selector_config", {}))
        self.appEntity = AppEntity(self.configPath)

    def run(self, payload: Any, **kwargs: Any) -> dict[str, Any]:
        keyword = self._resolveKeyword(payload, **kwargs)
        searchLimit = int(kwargs.get("search_limit", self.searchLimit))

        crawler = self.appEntity.get_crawler(self.crawlerName)
        if not hasattr(crawler, "search_questions"):
            raise RuntimeError("Configured crawler does not support search_questions.")

        searchResult = crawler.search_questions(keyword, limit=searchLimit)
        questions = searchResult.get("questions", [])

        titleSelector = self._createTitleSelector()
        selectedTitles = titleSelector.start(questions)

        return {
            "keyword": keyword,
            "questions": questions,
            "selected_titles": selectedTitles,
            "paging": searchResult.get("paging", {}),
        }

    def _createTitleSelector(self) -> TitleSelectorInterface:
        defaultAiConfig = self.appEntity.config_loader.get_ai_function_config()
        selectorConfig = dict(self.titleSelectorConfig)
        selectorConfig.setdefault("config_path", self.configPath)
        selectorConfig.setdefault("ai_function_name", defaultAiConfig.get("instance_name"))
        selectorConfig.setdefault("top_k", self.topK)

        selectorClass = self._resolveTitleSelectorClass(defaultAiConfig)
        selector = selectorClass(config=selectorConfig)
        if not isinstance(selector, TitleSelectorInterface):
            raise RuntimeError("Resolved title selector does not implement TitleSelectorInterface.")
        return selector

    @staticmethod
    def _resolveTitleSelectorClass(aiConfig: dict[str, Any]) -> type[TitleSelectorInterface]:
        provider = str(aiConfig.get("provider", "")).lower()
        adapter = str(aiConfig.get("adapter", "")).lower()

        if provider == "deepseek" or adapter == "deepseekaifunction":
            return DeepSeekTitleSelector

        raise RuntimeError(
            "No TitleSelectorInterface implementation is registered for the default ai_function."
        )

    @staticmethod
    def _resolveKeyword(payload: Any, **kwargs: Any) -> str:
        if isinstance(payload, str):
            keyword = payload.strip()
        elif isinstance(payload, dict):
            keyword = str(payload.get("keyword", kwargs.get("keyword", ""))).strip()
        else:
            keyword = str(kwargs.get("keyword", "")).strip()

        if not keyword:
            raise ValueError("ZhiHuSProcess requires a keyword to search Zhihu titles.")
        return keyword
