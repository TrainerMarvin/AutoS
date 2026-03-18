from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from Module import DeepSeekArticleScorer


class DummyAiFunction:
    def __init__(self, content: str) -> None:
        self.content = content
        self.lastArgs = None
        self.lastKwargs = None

    def run(self, *args, **kwargs):
        self.lastArgs = args
        self.lastKwargs = kwargs
        return {"content": self.content}


class DeepSeekArticleScorerTestCase(unittest.TestCase):
    def test_start_returns_numeric_score_from_json_response(self) -> None:
        with tempfile.TemporaryDirectory() as tempDir:
            standardPath = Path(tempDir) / "shit_standard.md"
            standardPath.write_text("reference article", encoding="utf-8")

            scorer = DeepSeekArticleScorer(
                config={
                    "config_path": "config.json",
                    "standard_file_path": str(standardPath),
                }
            )
            dummyAi = DummyAiFunction('{"score": 82, "reason": "close to reference"}')
            scorer.appEntity.get_ai_function = lambda name=None: dummyAi

            score = scorer.start("target article")

        self.assertEqual(score, 82.0)
        self.assertEqual(dummyAi.lastKwargs["response_format"], "json_object")
        self.assertIn("reference article", dummyAi.lastArgs[0])
        self.assertIn("target article", dummyAi.lastArgs[0])

    def test_start_extracts_json_from_wrapped_response(self) -> None:
        with tempfile.TemporaryDirectory() as tempDir:
            standardPath = Path(tempDir) / "shit_standard.md"
            standardPath.write_text("reference article", encoding="utf-8")

            scorer = DeepSeekArticleScorer(
                config={
                    "config_path": "config.json",
                    "standard_file_path": str(standardPath),
                }
            )
            scorer.appEntity.get_ai_function = lambda name=None: DummyAiFunction(
                '```json\n{"score": 80, "reason": "same level"}\n```'
            )

            score = scorer.start("target article")

        self.assertEqual(score, 80.0)


if __name__ == "__main__":
    unittest.main()
