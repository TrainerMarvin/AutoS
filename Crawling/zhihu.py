from __future__ import annotations

import json
import re
from html import unescape
from typing import Any
from urllib import error, parse, request

from Crawling.base import BaseCrawler


class ZhihuCrawler(BaseCrawler):
    """Best-effort Zhihu crawler for question search and answer extraction."""

    INITIAL_DATA_PATTERN = re.compile(
        r'<script id="js-initialData" type="text/json">(.*?)</script>',
        flags=re.DOTALL,
    )
    SEARCH_RESULT_PATTERN = re.compile(
        r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>\s*</h2>',
        flags=re.DOTALL | re.IGNORECASE,
    )
    SEARCH_SNIPPET_PATTERN = re.compile(
        r'<p[^>]*class="[^"]*b_lineclamp[^"]*"[^>]*>(.*?)</p>',
        flags=re.DOTALL | re.IGNORECASE,
    )

    def __init__(self, name: str = "zhihu", config: dict[str, Any] | None = None) -> None:
        super().__init__(name=name, config=config)
        self.base_url = str(self.config.get("base_url", "https://www.zhihu.com")).rstrip("/")
        self.timeout = float(self.config.get("timeout", 15))
        self.user_agent = str(
            self.config.get(
                "user_agent",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36",
            )
        )
        self.cookie = str(self.config.get("cookie", ""))
        self.authorization = str(self.config.get("authorization", ""))
        self.search_limit = int(self.config.get("search_limit", 10))
        self.answer_limit = int(self.config.get("answer_limit", 5))
        self.sort_by = str(self.config.get("sort_by", "default"))
        self.search_engine_url = str(
            self.config.get("search_engine_url", "https://cn.bing.com/search")
        ).rstrip("/")

    def fetch(self, target: str, **kwargs: Any) -> Any:
        target_type = kwargs.get("target_type", "search")
        if target_type == "search":
            return self.search_questions(
                keyword=target,
                limit=int(kwargs.get("limit", self.search_limit)),
                offset=int(kwargs.get("offset", 0)),
            )
        if target_type == "question_answers":
            return self.fetch_question_answers(
                question=target,
                limit=int(kwargs.get("limit", self.answer_limit)),
                offset=int(kwargs.get("offset", 0)),
                sort_by=str(kwargs.get("sort_by", self.sort_by)),
            )
        raise ValueError("Unsupported target_type. Use 'search' or 'question_answers'.")

    def parse(self, raw_content: Any, **kwargs: Any) -> Any:
        return raw_content

    def search_questions(self, keyword: str, limit: int | None = None, offset: int = 0) -> dict[str, Any]:
        resolved_limit = self.search_limit if limit is None else limit
        html = self._search_questions_html(keyword)
        questions = self._parse_search_results(html)
        sliced_questions = questions[offset : offset + max(resolved_limit, 1)]
        is_end = offset + len(sliced_questions) >= len(questions)
        return {
            "keyword": keyword,
            "questions": sliced_questions,
            "paging": {
                "is_end": is_end,
                "offset": offset,
                "limit": resolved_limit,
                "totals": len(questions),
            },
            "raw_response": {"html_length": len(html)},
        }

    def fetch_question_answers(
        self,
        question: str | int,
        limit: int | None = None,
        offset: int = 0,
        sort_by: str | None = None,
    ) -> dict[str, Any]:
        del sort_by
        state = self._fetch_question_page_state(question)
        question_id = self.extract_question_id(question)
        detail = self._parse_question_detail_from_state(state, question_id)
        answers = self._parse_answers_from_state(state, question_id)

        resolved_limit = self.answer_limit if limit is None else limit
        sliced_answers = answers[offset : offset + max(resolved_limit, 1)]
        is_end = offset + len(sliced_answers) >= len(answers)

        return {
            "question": detail,
            "answers": sliced_answers,
            "paging": {
                "is_end": is_end,
                "offset": offset,
                "limit": resolved_limit,
                "totals": len(answers),
            },
            "raw_response": {
                "question_id": question_id,
                "available_answers": len(answers),
            },
        }

    def fetch_question_detail(self, question: str | int) -> dict[str, Any]:
        state = self._fetch_question_page_state(question)
        question_id = self.extract_question_id(question)
        return self._parse_question_detail_from_state(state, question_id)

    def crawl_question(self, question: str | int, **kwargs: Any) -> dict[str, Any]:
        return self.fetch_question_answers(
            question=question,
            limit=int(kwargs.get("limit", self.answer_limit)),
            offset=int(kwargs.get("offset", 0)),
            sort_by=str(kwargs.get("sort_by", self.sort_by)),
        )

    def _search_questions_html(self, keyword: str) -> str:
        query = f"site:zhihu.com/question {keyword} 知乎"
        url = f"{self.search_engine_url}?{parse.urlencode({'q': query})}"
        return self._get_text(url, headers={"User-Agent": self.user_agent})

    def _fetch_question_page_state(self, question: str | int) -> dict[str, Any]:
        question_id = self.extract_question_id(question)
        url = f"{self.base_url}/question/{question_id}"
        html = self._get_text(url, headers=self._build_headers())
        return self._extract_initial_state(html)

    def _extract_initial_state(self, html: str) -> dict[str, Any]:
        matched = self.INITIAL_DATA_PATTERN.search(html)
        if not matched:
            raise RuntimeError("Unable to find js-initialData on the Zhihu page.")

        payload = json.loads(matched.group(1))
        state = payload.get("initialState")
        if not isinstance(state, dict):
            raise RuntimeError("Zhihu page does not contain a valid initialState payload.")
        return state

    def _parse_search_results(self, html: str) -> list[dict[str, Any]]:
        questions: list[dict[str, Any]] = []
        seen_urls: set[str] = set()

        matches = list(self.SEARCH_RESULT_PATTERN.finditer(html))
        for index, match in enumerate(matches):
            url = match.group(1)
            title_html = match.group(2)
            normalized_url = self._normalize_question_url(url)
            if not normalized_url or normalized_url in seen_urls:
                continue

            title = self._clean_search_title(title_html)
            question_id = self._extract_question_id_from_url(normalized_url)
            if not title or not question_id:
                continue

            next_start = matches[index + 1].start() if index + 1 < len(matches) else len(html)
            block = html[match.end() : next_start]
            snippet_match = self.SEARCH_SNIPPET_PATTERN.search(block)
            excerpt = self._normalize_text(snippet_match.group(1) if snippet_match else "")

            questions.append(
                {
                    "question_id": question_id,
                    "title": title,
                    "url": normalized_url,
                    "excerpt": excerpt,
                }
            )
            seen_urls.add(normalized_url)
        return questions

    def _parse_question_detail_from_state(self, state: dict[str, Any], question_id: str) -> dict[str, Any]:
        entities = state.get("entities", {})
        questions = entities.get("questions", {})
        question_data = questions.get(question_id)
        if not isinstance(question_data, dict):
            raise RuntimeError(f"Unable to find question {question_id} in Zhihu page state.")

        return {
            "question_id": str(question_data.get("id", question_id)),
            "title": self._normalize_text(question_data.get("title", "")),
            "excerpt": self._normalize_text(question_data.get("excerpt", "")),
            "url": f"{self.base_url}/question/{question_id}",
            "answer_count": question_data.get("answerCount"),
            "follower_count": question_data.get("followerCount"),
            "comment_count": question_data.get("commentCount"),
            "created": question_data.get("created"),
            "updated_time": question_data.get("updatedTime"),
            "raw_response": question_data,
        }

    def _parse_answers_from_state(self, state: dict[str, Any], question_id: str) -> list[dict[str, Any]]:
        entities = state.get("entities", {})
        answers_by_id = entities.get("answers", {})
        question_state = state.get("question", {}).get("answers", {}).get(question_id, {})
        answer_ids = question_state.get("ids", [])

        answers: list[dict[str, Any]] = []
        for item in answer_ids:
            answer_id = str(item.get("target", ""))
            answer_data = answers_by_id.get(answer_id)
            if not isinstance(answer_data, dict):
                continue

            author = answer_data.get("author") or {}
            content_html = answer_data.get("content") or ""
            answers.append(
                {
                    "answer_id": str(answer_data.get("id", answer_id)),
                    "author_name": author.get("name", ""),
                    "author_token": author.get("urlToken", ""),
                    "url": answer_data.get("url") or f"{self.base_url}/question/{question_id}/answer/{answer_id}",
                    "excerpt": self._normalize_text(answer_data.get("excerpt", "")),
                    "content_html": content_html,
                    "content_text": self._html_to_text(content_html),
                    "voteup_count": answer_data.get("voteupCount"),
                    "comment_count": answer_data.get("commentCount"),
                    "created_time": answer_data.get("createdTime"),
                    "updated_time": answer_data.get("updatedTime"),
                }
            )
        return answers

    def _get_text(self, url: str, headers: dict[str, str]) -> str:
        req = request.Request(url=url, headers=headers, method="GET")
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                return response.read().decode("utf-8", errors="ignore")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Zhihu request failed with HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"Zhihu request failed: {exc.reason}") from exc

    def _build_headers(self) -> dict[str, str]:
        headers = {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "Referer": f"{self.base_url}/",
            "User-Agent": self.user_agent,
        }
        if self.cookie:
            headers["Cookie"] = self.cookie
        if self.authorization:
            headers["Authorization"] = self.authorization
        return headers

    @staticmethod
    def extract_question_id(question: str | int) -> str:
        value = str(question).strip()
        matched = re.search(r"/question/(\d+)", value)
        if matched:
            return matched.group(1)
        if value.isdigit():
            return value
        raise ValueError("Unable to extract a Zhihu question id from the given input.")

    @classmethod
    def _extract_question_id_from_url(cls, url: str) -> str:
        matched = re.search(r"/question/(\d+)", url)
        return matched.group(1) if matched else ""

    def _normalize_question_url(self, url: str) -> str:
        normalized_url = unescape(url).strip()
        question_id = self._extract_question_id_from_url(normalized_url)
        if not question_id:
            return ""
        return f"{self.base_url}/question/{question_id}"

    @staticmethod
    def _clean_search_title(title_html: str) -> str:
        title = ZhihuCrawler._normalize_text(title_html)
        title = re.sub(r"\s*-\s*(知乎|Zhihu)\s*$", "", title, flags=re.IGNORECASE)
        return title

    @staticmethod
    def _normalize_text(value: Any) -> str:
        text = unescape(str(value or ""))
        text = re.sub(r"<[^>]+>", "", text)
        return re.sub(r"\s+", " ", text).strip()

    @classmethod
    def _html_to_text(cls, html_content: str) -> str:
        text = re.sub(r"(?is)<br\s*/?>", "\n", html_content)
        text = re.sub(r"(?is)</p\s*>", "\n\n", text)
        text = re.sub(r"(?is)<[^>]+>", "", text)
        text = unescape(text)
        text = text.replace("\xa0", " ")
        text = re.sub(r"\n{3,}", "\n\n", text)
        return "\n".join(line.strip() for line in text.splitlines()).strip()
