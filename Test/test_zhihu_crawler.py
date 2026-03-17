from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from Crawling import ZhihuCrawler


class ZhihuCrawlerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.crawler = ZhihuCrawler(config={"base_url": "https://www.zhihu.com", "timeout": 5})

    def test_search_questions_parses_titles_and_urls_from_search_html(self) -> None:
        search_html = """
        <html>
          <body>
            <li class="b_algo">
              <h2>
                <a href="https://www.zhihu.com/question/29138020">How to learn Python systematically? - Zhihu</a>
              </h2>
              <div class="b_caption">
                <p class="b_lineclamp2">A beginner asks for a learning path.</p>
              </div>
            </li>
            <li class="b_algo">
              <h2>
                <a href="https://www.zhihu.com/question/5553203334">How should a beginner learn python step by step? - Zhihu</a>
              </h2>
              <div class="b_caption">
                <p class="b_lineclamp2">A learning roadmap for beginners.</p>
              </div>
            </li>
            <li class="b_algo">
              <h2>
                <a href="https://www.zhihu.com/question/396071934">How can a beginner learn Python well? - Zhihu</a>
              </h2>
              <div class="b_caption">
                <p class="b_lineclamp2">From syntax to project practice.</p>
              </div>
            </li>
          </body>
        </html>
        """

        with patch.object(self.crawler, "_get_text", return_value=search_html):
            result = self.crawler.search_questions("Python", limit=2)

        self.assertEqual(result["keyword"], "Python")
        self.assertEqual(len(result["questions"]), 2)
        self.assertEqual(result["questions"][0]["question_id"], "29138020")
        self.assertEqual(result["questions"][0]["title"], "How to learn Python systematically?")
        self.assertEqual(
            result["questions"][0]["url"],
            "https://www.zhihu.com/question/29138020",
        )
        self.assertEqual(result["questions"][0]["excerpt"], "A beginner asks for a learning path.")
        self.assertFalse(result["paging"]["is_end"])

    def test_fetch_question_answers_parses_question_page_initial_state(self) -> None:
        initial_state = {
            "initialState": {
                "entities": {
                    "questions": {
                        "29138020": {
                            "id": "29138020",
                            "title": "How to learn Python systematically?",
                            "excerpt": "A beginner asks for a learning path.",
                            "answerCount": 2,
                            "followerCount": 123,
                            "commentCount": 4,
                            "created": 1427615118,
                            "updatedTime": 1571815492,
                        }
                    },
                    "answers": {
                        "1001": {
                            "id": "1001",
                            "author": {
                                "name": "AuthorA",
                                "urlToken": "author-a",
                            },
                            "excerpt": "Answer excerpt A",
                            "content": "<p>Answer A</p><p>Second paragraph</p>",
                            "voteupCount": 99,
                            "commentCount": 3,
                            "createdTime": 1700000001,
                            "updatedTime": 1700000002,
                        },
                        "1002": {
                            "id": "1002",
                            "author": {
                                "name": "AuthorB",
                                "urlToken": "author-b",
                            },
                            "excerpt": "Answer excerpt B",
                            "content": "<p>Answer B</p>",
                            "voteupCount": 88,
                            "commentCount": 2,
                            "createdTime": 1700000003,
                            "updatedTime": 1700000004,
                        },
                    },
                },
                "question": {
                    "answers": {
                        "29138020": {
                            "ids": [
                                {"target": "1001", "targetType": "answer"},
                                {"target": "1002", "targetType": "answer"},
                            ]
                        }
                    }
                },
            }
        }
        question_html = (
            '<html><body><script id="js-initialData" type="text/json">'
            + json.dumps(initial_state, ensure_ascii=False)
            + "</script></body></html>"
        )

        with patch.object(self.crawler, "_get_text", return_value=question_html):
            result = self.crawler.fetch_question_answers("29138020", limit=2)

        self.assertEqual(result["question"]["question_id"], "29138020")
        self.assertEqual(result["question"]["title"], "How to learn Python systematically?")
        self.assertEqual(len(result["answers"]), 2)
        self.assertEqual(result["answers"][0]["answer_id"], "1001")
        self.assertEqual(result["answers"][0]["author_name"], "AuthorA")
        self.assertEqual(
            result["answers"][0]["url"],
            "https://www.zhihu.com/question/29138020/answer/1001",
        )
        self.assertIn("Answer A", result["answers"][0]["content_text"])
        self.assertTrue(result["paging"]["is_end"])


if __name__ == "__main__":
    unittest.main()
