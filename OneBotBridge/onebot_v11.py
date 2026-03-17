from __future__ import annotations

import hmac
import json
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from hashlib import sha1
from typing import Any
from urllib import error, parse, request

from OneBotBridge.base import BaseOneBotBridge


class OneBotV11Bridge(BaseOneBotBridge):
    """Minimal OneBot v11 HTTP bridge focused on message delivery."""

    def __init__(self, name: str = "onebot_v11", config: dict[str, Any] | None = None) -> None:
        super().__init__(name=name, config=config)
        self.base_url = str(self.config.get("base_url", "")).rstrip("/")
        self.access_token = self.config.get("access_token")
        self.timeout = float(self.config.get("timeout", 10))
        self.secret = str(self.config.get("secret", ""))
        self.self_id = int(self.config.get("self_id", 0))
        self.receive_host = str(self.config.get("receive_host", "127.0.0.1"))
        self.receive_port = int(self.config.get("receive_port", 8080))
        self.receive_path = self._normalize_path(self.config.get("receive_path", "/onebot"))
        self.event_handler = None
        self.http_server: ThreadingHTTPServer | None = None
        self.server_thread: threading.Thread | None = None

    def setup(self) -> None:
        if not self.base_url:
            raise ValueError("OneBot base_url is required.")

    def normalize_event(self, event: dict[str, Any]) -> dict[str, Any]:
        return {
            "post_type": event.get("post_type"),
            "message_type": event.get("message_type"),
            "message_id": event.get("message_id"),
            "user_id": event.get("user_id"),
            "group_id": event.get("group_id"),
            "self_id": event.get("self_id"),
            "raw_message": event.get("raw_message"),
            "message": event.get("message"),
            "sender": event.get("sender", {}),
            "raw_event": event,
        }

    def handle_event(self, event: dict[str, Any]) -> dict[str, Any]:
        normalized = self.normalize_event(event)
        if normalized["post_type"] != "message":
            return normalized

        if normalized["message_type"] == "private":
            normalized["reply_target"] = normalized["user_id"]
        elif normalized["message_type"] == "group":
            normalized["reply_target"] = normalized["group_id"]
        else:
            normalized["reply_target"] = None
        return normalized

    def receive_event(self, event: dict[str, Any], **kwargs: Any) -> Any:
        normalized = self.handle_event(event)
        if self.self_id and normalized.get("self_id") not in {None, self.self_id}:
            return normalized

        if self.event_handler is None:
            return normalized
        return self.event_handler(normalized, **kwargs)

    def send_message(self, target_id: str | int, message: str, **kwargs: Any) -> dict[str, Any]:
        message_type = kwargs.get("message_type")
        auto_escape = bool(kwargs.get("auto_escape", False))

        if message_type == "private":
            return self.send_private_message(user_id=target_id, message=message, auto_escape=auto_escape)
        if message_type == "group":
            return self.send_group_message(group_id=target_id, message=message, auto_escape=auto_escape)

        raise ValueError("send_message requires message_type='private' or message_type='group'.")

    def send_private_message(
        self,
        user_id: str | int,
        message: str,
        auto_escape: bool = False,
    ) -> dict[str, Any]:
        payload = {
            "user_id": int(user_id),
            "message": message,
            "auto_escape": auto_escape,
        }
        return self._post("send_private_msg", payload)

    def send_group_message(
        self,
        group_id: str | int,
        message: str,
        auto_escape: bool = False,
    ) -> dict[str, Any]:
        payload = {
            "group_id": int(group_id),
            "message": message,
            "auto_escape": auto_escape,
        }
        return self._post("send_group_msg", payload)

    def reply(self, event: dict[str, Any], message: str, **kwargs: Any) -> dict[str, Any]:
        normalized = self.handle_event(event)
        message_type = normalized.get("message_type")
        reply_target = normalized.get("reply_target")

        if not reply_target or message_type not in {"private", "group"}:
            raise ValueError("The incoming event is not a replyable OneBot message event.")

        return self.send_message(reply_target, message, message_type=message_type, **kwargs)

    def register_event_handler(self, handler: Any) -> None:
        self.event_handler = handler

    def start_webhook_server(self, handler: Any | None = None) -> None:
        if handler is not None:
            self.register_event_handler(handler)
        if self.http_server is not None:
            return

        bridge = self

        class OneBotWebhookHandler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                if self.path != bridge.receive_path:
                    self.send_error(HTTPStatus.NOT_FOUND, "Unsupported webhook path.")
                    return

                content_length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(content_length)

                try:
                    bridge._verify_signature(raw_body, self.headers.get("X-Signature"))
                    event = json.loads(raw_body.decode("utf-8"))
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"status": "failed", "reason": str(exc)})
                    return

                try:
                    result = bridge.receive_event(event, headers=dict(self.headers.items()))
                except Exception as exc:  # noqa: BLE001
                    self._send_json(
                        HTTPStatus.INTERNAL_SERVER_ERROR,
                        {"status": "failed", "reason": str(exc)},
                    )
                    return

                if isinstance(result, dict):
                    self._send_json(HTTPStatus.OK, result)
                    return

                self.send_response(HTTPStatus.NO_CONTENT)
                self.end_headers()

            def do_GET(self) -> None:  # noqa: N802
                if self.path != bridge.receive_path:
                    self.send_error(HTTPStatus.NOT_FOUND, "Unsupported webhook path.")
                    return
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "adapter": bridge.name,
                        "receive_path": bridge.receive_path,
                    },
                )

            def log_message(self, format: str, *args: Any) -> None:
                return

            def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
                body = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.http_server = ThreadingHTTPServer((self.receive_host, self.receive_port), OneBotWebhookHandler)
        self.server_thread = threading.Thread(
            target=self.http_server.serve_forever,
            name=f"{self.name}_webhook_server",
            daemon=True,
        )
        self.server_thread.start()
        self.started = True

    def stop(self) -> None:
        if self.http_server is not None:
            self.http_server.shutdown()
            self.http_server.server_close()
            self.http_server = None
        if self.server_thread is not None:
            self.server_thread.join(timeout=1)
            self.server_thread = None
        super().stop()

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
                    return {"status": "ok", "retcode": 0, "data": None}
                return json.loads(response_body)
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"OneBot request failed with HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"OneBot request failed: {exc.reason}") from exc

    def _build_url(self, action: str) -> str:
        encoded_action = parse.quote(action.strip("/"))
        return f"{self.base_url}/{encoded_action}"

    def _build_headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
        }
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        return headers

    def _verify_signature(self, raw_body: bytes, signature: str | None) -> None:
        if not self.secret:
            return
        if not signature:
            raise ValueError("Missing X-Signature header.")

        expected = "sha1=" + hmac.new(self.secret.encode("utf-8"), raw_body, sha1).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise ValueError("Invalid X-Signature header.")

    @staticmethod
    def _normalize_path(path: Any) -> str:
        value = str(path or "/onebot").strip()
        if not value.startswith("/"):
            value = f"/{value}"
        return value.rstrip("/") or "/"
