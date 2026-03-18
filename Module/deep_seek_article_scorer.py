from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from Entity import AppEntity
from Module.Interface import ArticleScorerInterface


class DeepSeekArticleScorer(ArticleScorerInterface):
    """Score one article by calling the configured DeepSeek AI function."""

    def __init__(self, name: str = "deep_seek_article_scorer", config: dict[str, Any] | None = None) -> None:
        super().__init__(name=name, config=config)
        self.configPath = str(self.config.get("config_path", "config.json"))
        self.aiFunctionName = self.config.get("ai_function_name")
        self.standardFilePath = Path(
            self.config.get("standard_file_path", "LocalFile/shit_standard.md")
        )
        self.temperature = float(self.config.get("temperature", 0.1))
        self.appEntity = AppEntity(self.configPath)

    def start(self, article: str) -> float:
        normalizedArticle = str(article).strip()
        if not normalizedArticle:
            raise ValueError("Article cannot be empty.")

        aiFunction = self.appEntity.get_ai_function(name=self.aiFunctionName)
        result = aiFunction.run(
            self._buildUserPrompt(normalizedArticle),
            system_prompt=self._buildSystemPrompt(),
            response_format="json_object",
            temperature=self.temperature,
        )
        payload = self._parseAiResponse(result.get("content", ""))
        return self._normalizeScore(payload)

    def _buildSystemPrompt(self) -> str:
        return (
            "You are an article scoring assistant. "
            "You must score the target article on a 0-100 scale. "
            "You must return a strict JSON object only, with the schema "
            '{"score": 0, "reason": ""}. '
            "The score must be numeric. The reason must be concise."
        )

    def _buildUserPrompt(self, article: str) -> str:
        standardArticle = self._readStandardArticle()
        return "\n\n".join(
            [
                "\u8bf7\u6839\u636e\u4e0b\u9762\u7684\u53c2\u8003\u6837\u4f8b\uff0c\u5bf9\u76ee\u6807\u6587\u7ae0\u505a 0 \u5230 100 \u5206\u7684\u8bc4\u5206\u3002",
                "\u53c2\u8003\u6837\u4f8b\u6587\u7ae0\u56fa\u5b9a\u4e3a 80 \u5206\uff0c\u4f60\u9700\u8981\u4ee5\u5b83\u4f5c\u4e3a\u8bc4\u5206\u951a\u70b9\u3002",
                "\u8f93\u51fa\u8981\u6c42\uff1a\u53ea\u8fd4\u56de\u4e25\u683c JSON\uff0c\u5bf9\u8c61\u7ed3\u6784\u5fc5\u987b\u4e3a "
                '{"score": 0, "reason": "\u4e0d\u8d85\u8fc780\u5b57\u7684\u4e2d\u6587\u7406\u7531"}\u3002',
                "\u53c2\u8003\u6837\u4f8b\uff08\u56fa\u5b9a 80 \u5206\uff09\uff1a",
                standardArticle,
                "\u76ee\u6807\u6587\u7ae0\uff1a",
                article,
            ]
        )

    def _readStandardArticle(self) -> str:
        if not self.standardFilePath.exists():
            raise FileNotFoundError(f"Standard file not found: {self.standardFilePath}")

        raw = self.standardFilePath.read_bytes()
        for encoding in ("utf-8", "utf-8-sig", "gb18030"):
            try:
                return raw.decode(encoding).strip()
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", errors="ignore").strip()

    def _parseAiResponse(self, content: str) -> dict[str, Any]:
        if not content.strip():
            raise RuntimeError("AI returned an empty scoring result.")

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return json.loads(self._extractJsonObject(content))

    def _normalizeScore(self, payload: dict[str, Any]) -> float:
        if "score" not in payload:
            raise RuntimeError("AI response does not contain a score field.")

        score = float(payload["score"])
        if score < 0 or score > 100:
            raise RuntimeError("AI response score must be between 0 and 100.")
        return score

    @staticmethod
    def _extractJsonObject(content: str) -> str:
        fencedMatch = re.search(r"```json\s*(\{.*?\})\s*```", content, flags=re.DOTALL)
        if fencedMatch:
            return fencedMatch.group(1)

        braceMatch = re.search(r"(\{.*\})", content, flags=re.DOTALL)
        if braceMatch:
            return braceMatch.group(1)
        raise RuntimeError("Unable to extract JSON object from AI response.")
