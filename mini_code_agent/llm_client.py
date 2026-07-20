from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class OllamaConfig:
    base_url: str = "http://localhost:11434"
    num_ctx: int = 16384


class OllamaClient:
    def __init__(self, model: str, config: OllamaConfig | None = None, timeout_s: int = 300):
        self.model = model
        self.config = config or OllamaConfig()
        self.timeout_s = timeout_s

    def chat(self, messages: List[Dict[str, str]], *, temperature: float = 0.2) -> str:
        url = self.config.base_url.rstrip("/") + "/api/chat"
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_ctx": self.config.num_ctx,
            },
        }

        req = urllib.request.Request(
            url=url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                raw = resp.read().decode("utf-8")
        except Exception as e:
            raise RuntimeError(f"Failed to call Ollama at {url}: {e}") from e

        data = json.loads(raw)
        content = data.get("message", {}).get("content", "")
        if not content:
            raise RuntimeError(f"Ollama returned empty content: {raw[:500]}")
        return content
