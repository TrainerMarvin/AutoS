from __future__ import annotations

import json
import re
from html import unescape
from typing import Any
from urllib import error, parse, request

from Crawling.base import BaseCrawler


class ZhihuCrawler(BaseCrawler):
    """Best-effort Zhihu crawler for questions and answers."""

    DEFAULT_INCLUDE = (
        "data[*].object.question;data[*].object.title;"
        "data[*].object.excerpt;data[*].object.url"
    )
    DEFAULT_ANSWER_INCLUDE = (
        "data[*].is_normal,data[*].comment_count,data[*].content,data[*].excerpt,"
        "data[*].created_time,data[*].updated_time,data[*].voteup_count,"
        "data[*].author.name,data[*].author.url_token"
    )
    DEFAULT_DETAIL_INCLUDE = "title,excerpt,answer_count,follower_count,comment_count,created,updated_time"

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
        params = {
            "t": "general",
            "q": keyword,
            "offset": max(offset, 0),
            "limit": max(resolved_limit, 1),
            "include": self.DEFAULT_INCLUDE,
            "vertical": "question",
            "correction": 1,
            "lc_idx": 0,
            "show_all_topics": 0,
            "search_source": "Normal",
        }
        payload = self._get_json("/api/v4/search_v3", params=params)
        questions = self._parse_search_results(payload)
        return {
            "keyword": keyword,
            "questions": questions,
            "paging": payload.get("paging", {}),
            "raw_response": payload,
        }

    def fetch_question_answers(
        self,
        question: str | int,
        limit: int | None = None,
        offset: int = 0,
        sort_by: str | None = None,
    ) -> dict[str, Any]:
        question_id = self.extract_question_id(question)
        detail = self.fetch_question_detail(question_id)
        resolved_limit = self.answer_limit if limit is None else limit
        params = {
            "limit": max(resolved_limit, 1),
            "offset": max(offset, 0),
            "sort_by": sort_by or self.sort_by,
            "include": self.DEFAULT_ANSWER_INCLUDE,
        }
        payload = self._get_json(f"/api/v4/questions/{question_id}/answers", params=params)
        answers = self._parse_answers(payload)
        return {
            "question": detail,
            "answers": answers,
            "paging": payload.get("paging", {}),
            "raw_response": payload,
        }

    def fetch_question_detail(self, question: str | int) -> dict[str, Any]:
        question_id = self.extract_question_id(question)
        payload = self._get_json(
            f"/api/v4/questions/{question_id}",
            params={"include": self.DEFAULT_DETAIL_INCLUDE},
        )
        return {
            "question_id": str(payload.get("id", question_id)),
            "title": payload.get("title", ""),
            "excerpt": payload.get("excerpt", ""),
            "url": f"{self.base_url}/question/{question_id}",
            "answer_count": payload.get("answer_count"),
            "follower_count": payload.get("follower_count"),
            "comment_count": payload.get("comment_count"),
            "created": payload.get("created"),
            "updated_time": payload.get("updated_time"),
            "raw_response": payload,
        }

    def crawl_question(self, question: str | int, **kwargs: Any) -> dict[str, Any]:
        return self.fetch_question_answers(
            question=question,
            limit=int(kwargs.get("limit", self.answer_limit)),
            offset=int(kwargs.get("offset", 0)),
            sort_by=str(kwargs.get("sort_by", self.sort_by)),
        )

    def _get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = self._build_url(path, params=params)
        req = request.Request(url=url, headers=self._build_headers(), method="GET")
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
                if not body:
                    raise RuntimeError(f"Zhihu returned an empty response for {path}.")
                return json.loads(body)
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Zhihu request failed with HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"Zhihu request failed: {exc.reason}") from exc

    def _parse_search_results(self, payload: dict[str, Any]) -> list[dict[str, Any]]:
        questions: list[dict[str, Any]] = []
        for item in payload.get("data", []):
            question = self._extract_question_object(item)
            if not question:
                continue

            question_id = self._extract_question_id_from_object(question)
            title = self._normalize_text(question.get("title", ""))
            if not question_id or not title:
                continue

            url = question.get("url") or f"{self.base_url}/question/{question_id}"
            questions.append(
                {
                    "question_id": question_id,
                    "title": title,
                    "url": url,
                    "excerpt": self._normalize_text(question.get("excerpt", "")),
                }
            )
        return questions

    def _parse_answers(self, payload: dict[str, Any]) -> list[dict[str, Any]]:
        answers: list[dict[str, Any]] = []
        for item in payload.get("data", []):
            author = item.get("author") or {}
            content_html = item.get("content") or ""
            answers.append(
                {
                    "answer_id": str(item.get("id", "")),
                    "author_name": author.get("name", ""),
                    "author_token": author.get("url_token", ""),
                    "url": item.get("url", ""),
                    "excerpt": self._normalize_text(item.get("excerpt", "")),
                    "content_html": content_html,
                    "content_text": self._html_to_text(content_html),
                    "voteup_count": item.get("voteup_count"),
                    "comment_count": item.get("comment_count"),
                    "created_time": item.get("created_time"),
                    "updated_time": item.get("updated_time"),
                }
            )
        return answers

    def _extract_question_object(self, item: dict[str, Any]) -> dict[str, Any] | None:
        if item.get("object_type") == "question" and isinstance(item.get("object"), dict):
            return item["object"]

        obj = item.get("object")
        if isinstance(obj, dict):
            if obj.get("type") == "question":
                return obj
            if isinstance(obj.get("question"), dict):
                return obj["question"]

        if isinstance(item.get("question"), dict):
            return item["question"]
        return None

    def _build_url(self, path: str, params: dict[str, Any] | None = None) -> str:
        clean_path = "/" + path.strip("/")
        url = f"{self.base_url}{clean_path}"
        if params:
            query = parse.urlencode(params, doseq=True)
            return f"{url}?{query}"
        return url

    def _build_headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json, text/plain, */*",
            "Referer": f"{self.base_url}/",
            "User-Agent": self.user_agent,
            "X-Requested-With": "fetch",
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

    @staticmethod
    def _extract_question_id_from_object(question: dict[str, Any]) -> str:
        question_id = question.get("id")
        if question_id:
            return str(question_id)
        url = str(question.get("url", ""))
        matched = re.search(r"/question/(\d+)", url)
        return matched.group(1) if matched else ""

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
