from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from Entity import AppEntity, ConfigLoader
from Module import DeepSeekArticleScorer, DeepSeekTitleSelector


class ModuleResolutionTestCase(unittest.TestCase):
    def test_get_module_config_follows_default_ai_provider(self) -> None:
        with tempfile.TemporaryDirectory() as tempDir:
            configPath = self._writeConfig(tempDir)
            loader = ConfigLoader(configPath)

            titleSelectorConfig = loader.get_module_config("title_selector")
            articleScorerConfig = loader.get_module_config("article_scorer")

        self.assertEqual(titleSelectorConfig["provider"], "deepseek")
        self.assertEqual(titleSelectorConfig["adapter"], "DeepSeekTitleSelector")
        self.assertEqual(articleScorerConfig["provider"], "deepseek")
        self.assertEqual(articleScorerConfig["adapter"], "DeepSeekArticleScorer")

    def test_app_entity_creates_modules_from_default_ai_provider(self) -> None:
        with tempfile.TemporaryDirectory() as tempDir:
            configPath = self._writeConfig(tempDir)
            appEntity = AppEntity(configPath)

            titleSelector = appEntity.get_title_selector(config={"top_k": 5})
            articleScorer = appEntity.get_article_scorer()

        self.assertIsInstance(titleSelector, DeepSeekTitleSelector)
        self.assertEqual(titleSelector.aiFunctionName, "deepseek_default")
        self.assertEqual(titleSelector.topK, 5)
        self.assertIsInstance(articleScorer, DeepSeekArticleScorer)
        self.assertEqual(articleScorer.aiFunctionName, "deepseek_default")

    def _writeConfig(self, tempDir: str) -> str:
        configPath = Path(tempDir) / "config.json"
        standardPath = Path(tempDir) / "shit_standard.md"
        standardPath.write_text("anchor article", encoding="utf-8")
        configPath.write_text(
            json.dumps(
                {
                    "ai_function": {
                        "default_prompt": "assistant_default",
                        "prompts": {
                            "assistant_default": "You are a helpful assistant.",
                            "zhihu_title_selector": "Select suspicious titles.",
                        },
                        "default_api": "deepseek_default",
                        "apis": {
                            "deepseek_default": {
                                "provider": "deepseek",
                                "adapter": "DeepSeekAiFunction",
                                "api_key": "test-key",
                                "base_url": "https://api.deepseek.com",
                                "model": "deepseek-chat",
                            }
                        },
                    },
                    "module": {
                        "title_selector": {
                            "default_provider": "follow_default_ai",
                            "providers": {
                                "deepseek": {
                                    "adapter": "DeepSeekTitleSelector",
                                    "prompt_name": "zhihu_title_selector",
                                    "top_k": 3,
                                }
                            },
                        },
                        "article_scorer": {
                            "default_provider": "follow_default_ai",
                            "providers": {
                                "deepseek": {
                                    "adapter": "DeepSeekArticleScorer",
                                    "standard_file_path": str(standardPath),
                                }
                            },
                        },
                    },
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return str(configPath)


if __name__ == "__main__":
    unittest.main()
