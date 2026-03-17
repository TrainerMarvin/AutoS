from __future__ import annotations

import json
from typing import Any
from urllib import error, parse, request

from AiFunction.base import BaseAiFunction


class DeepSeekAiFunction(BaseAiFunction):
    """DeepSeek chat-completions client based on the official HTTP API."""

    def __init__(self, name: str = "deepseek", config: dict[str, Any] | None = None) -> None:
        super().__init__(name=name, config=config)
        self.api_key = str(self.config.get("api_key", ""))
        self.base_url = str(self.config.get("base_url", "https://api.deepseek.com")).rstrip("/")
        self.model = str(self.config.get("model", "deepseek-chat"))
        self.timeout = float(self.config.get("timeout", 30))
        self.system_prompt = str(self.config.get("system_prompt", "You are a helpful assistant."))
        self.temperature = self.config.get("temperature", 1)
        self.top_p = self.config.get("top_p", 1)
        self.max_tokens = self.config.get("max_tokens")
        self.presence_penalty = self.config.get("presence_penalty", 0)
        self.frequency_penalty = self.config.get("frequency_penalty", 0)
        self.response_format = str(self.config.get("response_format", "text"))
        self.thinking_enabled = bool(self.config.get("thinking_enabled", False))

    def setup(self) -> None:
        if not self.api_key:
            raise ValueError("DeepSeek api_key is required.")
        if not self.base_url:
            raise ValueError("DeepSeek base_url is required.")

    def build_payload(self, content: str, **kwargs: Any) -> dict[str, Any]:
        messages = self.build_messages(
            content=content,
            system_prompt=kwargs.get("system_prompt"),
            history=kwargs.get("history"),
        )
        payload = self.chat(messages=messages, **kwargs)
        return payload

    def build_messages(
        self,
        content: str,
        system_prompt: str | None = None,
        history: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = []
        resolved_system_prompt = self.system_prompt if system_prompt is None else system_prompt

        if resolved_system_prompt:
            messages.append({"role": "system", "content": resolved_system_prompt})
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": content})
        return messages

    def chat(self, messages: list[dict[str, Any]], **kwargs: Any) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "stream": False,
            "temperature": kwargs.get("temperature", self.temperature),
            "top_p": kwargs.get("top_p", self.top_p),
            "presence_penalty": kwargs.get("presence_penalty", self.presence_penalty),
            "frequency_penalty": kwargs.get("frequency_penalty", self.frequency_penalty),
        }

        max_tokens = kwargs.get("max_tokens", self.max_tokens)
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        response_format = kwargs.get("response_format", self.response_format)
        if response_format == "json_object":
            payload["response_format"] = {"type": "json_object"}

        thinking_enabled = kwargs.get("thinking_enabled", self.thinking_enabled)
        if thinking_enabled:
            payload["thinking"] = {"type": "enabled"}

        tools = kwargs.get("tools")
        if tools:
            payload["tools"] = tools

        tool_choice = kwargs.get("tool_choice")
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice

        return payload

    def run(self, content: str, **kwargs: Any) -> dict[str, Any]:
        payload = self.build_payload(content, **kwargs)
        response = self._post("chat/completions", payload)
        return self._parse_response(response)

    def _post(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.setup()
        url = self._build_url(action)
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            url=url,
            data=body,
            headers=self._build_headers(),
            method="POST",
        )

        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                response_body = response.read().decode("utf-8")
                if not response_body:
                    raise RuntimeError("DeepSeek returned an empty response.")
                return json.loads(response_body)
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"DeepSeek request failed with HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"DeepSeek request failed: {exc.reason}") from exc

    def _parse_response(self, response: dict[str, Any]) -> dict[str, Any]:
        choices = response.get("choices") or []
        if not choices:
            raise RuntimeError("DeepSeek response does not contain choices.")

        first_choice = choices[0]
        message = first_choice.get("message") or {}
        return {
            "content": message.get("content", ""),
            "reasoning_content": message.get("reasoning_content"),
            "tool_calls": message.get("tool_calls", []),
            "role": message.get("role", "assistant"),
            "finish_reason": first_choice.get("finish_reason"),
            "model": response.get("model"),
            "usage": response.get("usage", {}),
            "raw_response": response,
        }

    def _build_url(self, action: str) -> str:
        encoded_parts = [parse.quote(part) for part in action.strip("/").split("/")]
        return f"{self.base_url}/{'/'.join(encoded_parts)}"

    def _build_headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
