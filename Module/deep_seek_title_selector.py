from __future__ import annotations

import json
import re
from typing import Any

from Entity import AppEntity
from Module.Interface import TitleSelectorInterface


class DeepSeekTitleSelector(TitleSelectorInterface):
    """Select suspicious titles by calling the configured DeepSeek AI function."""

    def __init__(self, name: str = "deep_seek_title_selector", config: dict[str, Any] | None = None) -> None:
        super().__init__(name=name, config=config)
        self.configPath = str(self.config.get("config_path", "config.json"))
        self.aiFunctionName = self.config.get("ai_function_name")
        self.promptName = str(self.config.get("prompt_name", "zhihu_title_selector"))
        self.topK = int(self.config.get("top_k", 3))
        self.temperature = float(self.config.get("temperature", 0.2))
        self.maxReasonLength = int(self.config.get("max_reason_length", 30))
        self.appEntity = AppEntity(self.configPath)

    def start(self, titles: list[Any]) -> list[Any]:
        candidates = self._normalizeCandidates(titles)
        if len(candidates) < self.topK:
            raise ValueError(f"At least {self.topK} non-empty titles are required.")

        aiFunction = self.appEntity.get_ai_function(
            name=self.aiFunctionName,
            prompt_name=self.promptName,
        )
        result = aiFunction.run(
            self._buildUserPrompt(candidates),
            response_format="json_object",
            temperature=self.temperature,
        )
        payload = self._parseAiResponse(result.get("content", ""))
        return self._normalizeResult(payload, candidates)

    def _normalizeCandidates(self, titles: list[Any]) -> list[dict[str, Any]]:
        candidates: list[dict[str, Any]] = []
        for item in titles:
            if isinstance(item, str):
                title = self._normalizeTitle(item)
                if title:
                    candidates.append(
                        {
                            "title": title,
                            "url": "",
                            "questionId": "",
                            "excerpt": "",
                        }
                    )
                continue

            if not isinstance(item, dict):
                continue

            title = self._normalizeTitle(item.get("title", ""))
            if not title:
                continue

            candidates.append(
                {
                    "title": title,
                    "url": str(item.get("url", "")).strip(),
                    "questionId": str(item.get("question_id", item.get("questionId", ""))).strip(),
                    "excerpt": str(item.get("excerpt", "")).strip(),
                }
            )
        return candidates

    def _buildUserPrompt(self, candidates: list[dict[str, Any]]) -> str:
        numberedTitles = [
            f"{index}. {candidate['title']}"
            for index, candidate in enumerate(candidates, start=1)
        ]
        return "\n".join(
            [
                "\u8bf7\u4ece\u4e0b\u5217\u6807\u9898\u4e2d\u9009\u62e9\u51fa\u6700\u5bb9\u6613\u51fa\u73b0\u9006\u5929\u3001\u4ee4\u4eba\u751f\u7591\u5185\u5bb9\u76843\u4e2a\u6807\u9898\u3002",
                "\u6807\u9898\u5217\u8868\uff1a",
                *numberedTitles,
            ]
        )

    def _parseAiResponse(self, content: str) -> dict[str, Any]:
        if not content.strip():
            raise RuntimeError("AI returned an empty selection result.")

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return json.loads(self._extractJsonObject(content))

    def _normalizeResult(self, payload: dict[str, Any], candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        selectedTitles = payload.get("selected_titles")
        if not isinstance(selectedTitles, list) or len(selectedTitles) != self.topK:
            raise RuntimeError(f"AI response must contain exactly {self.topK} selected_titles.")

        normalizedItems: list[dict[str, Any]] = []
        seenIndexes: set[int] = set()

        for expectedRank, item in enumerate(selectedTitles, start=1):
            if not isinstance(item, dict):
                raise RuntimeError("Each selected title entry must be an object.")

            index = int(item.get("index"))
            rank = int(item.get("rank"))
            title = str(item.get("title", "")).strip()
            reason = self._truncateText(str(item.get("reason", "")).strip(), self.maxReasonLength)

            if rank != expectedRank:
                raise RuntimeError("AI response ranks are not in the expected order.")
            if index < 1 or index > len(candidates):
                raise RuntimeError("AI response contains an out-of-range title index.")
            if index in seenIndexes:
                raise RuntimeError("AI response contains duplicate title indexes.")

            candidate = candidates[index - 1]
            if not title:
                title = candidate["title"]
            if not reason:
                raise RuntimeError("AI response reason cannot be empty.")

            normalizedItems.append(
                {
                    "rank": rank,
                    "index": index,
                    "title": candidate["title"],
                    "reason": reason,
                    "url": candidate["url"],
                    "questionId": candidate["questionId"],
                    "excerpt": candidate["excerpt"],
                }
            )
            seenIndexes.add(index)
        return normalizedItems

    @staticmethod
    def _extractJsonObject(content: str) -> str:
        fencedMatch = re.search(r"```json\s*(\{.*?\})\s*```", content, flags=re.DOTALL)
        if fencedMatch:
            return fencedMatch.group(1)

        braceMatch = re.search(r"(\{.*\})", content, flags=re.DOTALL)
        if braceMatch:
            return braceMatch.group(1)
        raise RuntimeError("Unable to extract JSON object from AI response.")

    @staticmethod
    def _normalizeTitle(title: Any) -> str:
        return re.sub(r"\s+", " ", str(title).strip())

    @staticmethod
    def _truncateText(text: str, maxLength: int) -> str:
        if len(text) <= maxLength:
            return text
        if maxLength <= 3:
            return text[:maxLength]
        return text[: maxLength - 3].rstrip() + "..."
