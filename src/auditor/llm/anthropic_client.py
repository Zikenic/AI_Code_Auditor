"""Anthropic Messages API client supporting direct Anthropic API and local gateway endpoints.

CRITICAL POLICY:
- Never print, log, or leak secret keys or tokens.
- Credentials loaded safely from .env.txt via GatewayCredentials.
- Supports Claude Sonnet 4.6 adaptive thinking:
  - thinking: {"type": "adaptive"}
  - output_config: {"effort": "medium"}
  - temperature: omitted
- Handles both standard JSON and Server-Sent Events (SSE) streaming responses transparently,
  reconstructing text deltas and usage token counts accurately.
"""

from __future__ import annotations

import datetime
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from auditor.llm.credentials import GatewayCredentials, load_gateway_credentials
from auditor.llm.engine import ILlmApiClient

_SAFE_ROUTER_HEADERS = {
    "server",
    "x-model",
    "x-request-id",
    "anthropic-version",
    "content-type",
    "via",
    "x-powered-by",
}


def _append_token_log(token_log_path: Path | None, entry: dict[str, Any]) -> None:
    if token_log_path is None:
        return
    token_log_path.parent.mkdir(parents=True, exist_ok=True)
    with token_log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


class LlmTruncationError(RuntimeError):
    """Raised when LLM generation is truncated due to reaching max_tokens ceiling."""

    def __init__(
        self,
        message: str,
        stop_reason: str = "max_tokens",
        p_tokens: int = 0,
        c_tokens: int = 0,
        max_tokens: int = 0,
        partial_text: str = "",
    ):
        super().__init__(message)
        self.stop_reason = stop_reason
        self.p_tokens = p_tokens
        self.c_tokens = c_tokens
        self.max_tokens = max_tokens
        self.partial_text = partial_text


class AnthropicApiClient(ILlmApiClient):
    """Production Anthropic Messages API client for direct or gateway endpoints."""

    def __init__(
        self,
        credentials: GatewayCredentials | None = None,
        timeout: float = 180.0,
        max_retries: int = 3,
        token_log_path: Path | str | None = None,
    ):
        self.credentials = credentials or load_gateway_credentials()
        self.timeout = timeout
        self.max_retries = max_retries
        self.endpoint_url = f"{self.credentials.base_url}/v1/messages"
        self.token_log_path = Path(token_log_path) if token_log_path is not None else None
        self._req_run_id: str | None = None
        self._req_config: str | None = None
        self._req_case_id: str | None = None
        self.last_response_metadata: dict[str, Any] = {}

    def set_request_context(
        self,
        run_id: str | None = None,
        config: str | None = None,
        case_id: str | None = None,
    ) -> None:
        """Set attribution fields for subsequent token_log.jsonl entries."""
        self._req_run_id = run_id
        self._req_config = config
        self._req_case_id = case_id

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        model_id: str,
        thinking_type: str = "adaptive",
        thinking_effort: str = "medium",
    ) -> tuple[str, int, int]:
        """Execute generation request via /v1/messages and return (completion_text, prompt_tokens, completion_tokens)."""
        payload: dict[str, Any] = {
            "model": model_id,
            "max_tokens": max_tokens,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }

        # Adaptive thinking configuration per Phase 4A
        if thinking_type:
            payload["thinking"] = {"type": thinking_type}
        if thinking_effort:
            payload["output_config"] = {"effort": thinking_effort}

        # Temperature is strictly omitted

        headers = {
            "Authorization": f"Bearer {self.credentials.api_key}",
            "Content-Type": "application/json",
        }

        data_bytes = json.dumps(payload).encode("utf-8")

        for attempt in range(1, self.max_retries + 1):
            req = urllib.request.Request(self.endpoint_url, data=data_bytes, headers=headers, method="POST")
            t0 = time.monotonic()
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    http_status = getattr(resp, "status", 200)
                    raw_hdrs = dict(getattr(resp, "headers", {}).items()) if getattr(resp, "headers", None) else {}
                    router_headers = {k: v for k, v in raw_hdrs.items() if k.lower() in _SAFE_ROUTER_HEADERS}
                    resp_bytes = resp.read()
                    latency_s = round(time.monotonic() - t0, 3)

                    resp_model: str | None = None
                    if resp_bytes.startswith(b"event:") or b"data: " in resp_bytes:
                        completion_text, p_tokens, c_tokens, stop_reason = self._parse_sse_stream(resp_bytes)
                    else:
                        resp_data = json.loads(resp_bytes.decode("utf-8"))
                        resp_model = resp_data.get("model") if isinstance(resp_data, dict) else None
                        completion_text, p_tokens, c_tokens, stop_reason = self._parse_json_response(resp_data)

                    self.last_response_metadata = {
                        "http_status": http_status,
                        "response_model": resp_model,
                        "router_headers": router_headers,
                        "stop_reason": stop_reason,
                    }
                    _append_token_log(
                        self.token_log_path,
                        {
                            "timestamp_utc": datetime.datetime.now(datetime.UTC).isoformat(),
                            "run_id": self._req_run_id,
                            "config": self._req_config,
                            "case_id": self._req_case_id,
                            "endpoint": "/v1/messages",
                            "model": model_id,
                            "input_tokens": p_tokens,
                            "output_tokens": c_tokens,
                            "stop_reason": stop_reason,
                            "http_status": http_status,
                            "latency_s": latency_s,
                            "response_model": resp_model,
                            "router_headers": router_headers,
                        },
                    )

                    if stop_reason == "max_tokens":
                        raise LlmTruncationError(
                            f"LLM generation was truncated due to max_tokens limit ({c_tokens}/{max_tokens} tokens, stop_reason={stop_reason}).",
                            stop_reason=stop_reason,
                            p_tokens=p_tokens,
                            c_tokens=c_tokens,
                            max_tokens=max_tokens,
                            partial_text=completion_text,
                        )

                    return completion_text, p_tokens, c_tokens

            except urllib.error.HTTPError as e:
                latency_s = round(time.monotonic() - t0, 3)
                err_content = e.read().decode("utf-8", errors="replace")
                _append_token_log(
                    self.token_log_path,
                    {
                        "timestamp_utc": datetime.datetime.now(datetime.UTC).isoformat(),
                        "run_id": self._req_run_id,
                        "config": self._req_config,
                        "case_id": self._req_case_id,
                        "endpoint": "/v1/messages",
                        "model": model_id,
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "stop_reason": "http_error",
                        "http_status": e.code,
                        "latency_s": latency_s,
                    },
                )
                if e.code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    time.sleep(2**attempt * 2)
                    continue
                raise RuntimeError(f"HTTP error {e.code} during LLM generation: {err_content}") from e
            except urllib.error.URLError as e:
                latency_s = round(time.monotonic() - t0, 3)
                _append_token_log(
                    self.token_log_path,
                    {
                        "timestamp_utc": datetime.datetime.now(datetime.UTC).isoformat(),
                        "run_id": self._req_run_id,
                        "config": self._req_config,
                        "case_id": self._req_case_id,
                        "endpoint": "/v1/messages",
                        "model": model_id,
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "stop_reason": "url_error",
                        "http_status": None,
                        "latency_s": latency_s,
                    },
                )
                if attempt < self.max_retries:
                    time.sleep(2**attempt)
                    continue
                raise RuntimeError(f"Connection error during LLM generation: {str(e)}") from e
            except Exception:
                raise

        raise RuntimeError("Exceeded maximum retries calling Messages API.")

    def _parse_json_response(self, resp_data: dict[str, Any]) -> tuple[str, int, int, str]:
        """Parse standard Anthropic or OpenAI-compatible JSON message response."""
        # 1. Anthropic messages format
        if "content" in resp_data:
            content_blocks = resp_data.get("content", [])
            text_parts: list[str] = []
            for block in content_blocks:
                if isinstance(block, dict) and block.get("type") == "text":
                    text_parts.append(block.get("text", ""))
                elif hasattr(block, "text"):
                    text_parts.append(block.text)

            completion_text = "\n".join(text_parts).strip()
            usage = resp_data.get("usage", {})
            p_tokens = int(usage.get("input_tokens", 0))
            c_tokens = int(usage.get("output_tokens", 0))
            stop_reason = str(resp_data.get("stop_reason", "end_turn"))
            return completion_text, p_tokens, c_tokens, stop_reason

        # 2. OpenAI chat completion format
        if "choices" in resp_data:
            choices = resp_data.get("choices", [])
            msg = choices[0].get("message", {}) if choices else {}
            completion_text = str(msg.get("content", "")).strip()
            usage = resp_data.get("usage", {})
            p_tokens = int(usage.get("prompt_tokens", 0))
            c_tokens = int(usage.get("completion_tokens", 0))
            stop_reason = str(choices[0].get("finish_reason", "stop")) if choices else "stop"
            return completion_text, p_tokens, c_tokens, stop_reason

        raise ValueError(f"Unrecognized response payload structure: {list(resp_data.keys())}")

    def _parse_sse_stream(self, raw_bytes: bytes) -> tuple[str, int, int, str]:
        """Parse Server-Sent Events (SSE) byte stream into text, tokens, and stop reason."""
        lines = raw_bytes.splitlines()
        text_accum: list[str] = []
        p_tokens = 0
        c_tokens = 0
        stop_reason = "end_turn"

        for line in lines:
            line_str = line.decode("utf-8", errors="replace").strip()
            if not line_str.startswith("data: "):
                continue

            data_payload = line_str[6:].strip()
            if not data_payload or data_payload == "[DONE]":
                continue

            try:
                event = json.loads(data_payload)
            except json.JSONDecodeError:
                continue

            event_type = event.get("type")

            # Content block delta
            if event_type == "content_block_delta":
                delta = event.get("delta", {})
                if delta.get("type") == "text_delta":
                    text_accum.append(delta.get("text", ""))

            # Message delta contains final usage and stop_reason
            elif event_type == "message_delta":
                delta = event.get("delta", {})
                if "stop_reason" in delta and delta["stop_reason"]:
                    stop_reason = str(delta["stop_reason"])
                usage = event.get("usage", {})
                if "input_tokens" in usage:
                    p_tokens = int(usage["input_tokens"])
                if "output_tokens" in usage:
                    c_tokens = int(usage["output_tokens"])

            # Message start may contain initial input tokens
            elif event_type == "message_start":
                msg = event.get("message", {})
                usage = msg.get("usage", {})
                if "input_tokens" in usage and p_tokens == 0:
                    p_tokens = int(usage["input_tokens"])

        completion_text = "".join(text_accum).strip()
        return completion_text, p_tokens, c_tokens, stop_reason
