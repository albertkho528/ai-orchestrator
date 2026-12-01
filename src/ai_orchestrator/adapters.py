"""Worker adapters sharing a single task contract: Manual GUI (free-first) and OpenAI-compatible API."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class WorkerResponse:
    """Normalized output returned by any worker adapter."""

    worker: str
    raw_text: str
    api_cost_usd: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0


class WorkerAdapter(Protocol):
    """Common interface so manual GUI handoffs can be swapped for APIs without changing tasks."""

    name: str

    def execute(self, prompt: str) -> WorkerResponse:
        ...


class OpenAICompatAdapter:
    """Minimal stdlib OpenAI-compatible HTTP adapter.

    Works with DeepSeek API, OpenRouter, LiteLLM proxy, Ollama (localhost),
    Alibaba Qwen, Moonshot Kimi, Z.ai, Mistral, and OpenAI without extra SDKs.
    """

    def __init__(
        self,
        model: str,
        base_url: str,
        api_key_env: str = "AI_ORCHESTRATOR_API_KEY",
        timeout_seconds: int = 120,
        input_price_per_m: float = 0.0,
        output_price_per_m: float = 0.0,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key_env = api_key_env
        self.timeout_seconds = timeout_seconds
        self.input_price_per_m = input_price_per_m
        self.output_price_per_m = output_price_per_m
        self.name = f"openai_compat:{model}"

    def execute(self, prompt: str) -> WorkerResponse:
        api_key = os.environ.get(self.api_key_env, "")
        is_local = self.base_url.startswith("http://localhost") or self.base_url.startswith(
            "http://127.0.0.1"
        )
        if not api_key and not is_local:
            raise RuntimeError(
                f"Missing API key in environment variable `{self.api_key_env}` for {self.base_url}."
            )

        url = f"{self.base_url}/chat/completions"
        payload = json.dumps(
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
            }
        ).encode("utf-8")

        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:400]
            raise RuntimeError(f"API HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"API connection error: {exc.reason}") from exc

        content = body["choices"][0]["message"]["content"]
        usage = body.get("usage", {})
        in_tok = int(usage.get("prompt_tokens", 0))
        out_tok = int(usage.get("completion_tokens", 0))
        cost = (in_tok / 1_000_000.0) * self.input_price_per_m + (
            out_tok / 1_000_000.0
        ) * self.output_price_per_m

        return WorkerResponse(
            worker=self.name,
            raw_text=content,
            api_cost_usd=round(cost, 6),
            input_tokens=in_tok,
            output_tokens=out_tok,
        )
