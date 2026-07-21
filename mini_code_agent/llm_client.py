from __future__ import annotations

import json
import sys
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional


@dataclass(frozen=True)
class OllamaConfig:
    base_url: str = "http://localhost:11434"
    num_ctx: int = 16384


class OllamaClient:
    def __init__(self, model: str, config: OllamaConfig | None = None, timeout_s: int = 300):
        self.model = model
        self.config = config or OllamaConfig()
        self.timeout_s = timeout_s

    def chat(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: float = 0.2,
        stream: bool = True,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> str:
        url = self.config.base_url.rstrip("/") + "/api/chat"
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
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
                if not stream:
                    raw = resp.read().decode("utf-8")
                    data = json.loads(raw)
                    content = data.get("message", {}).get("content", "")
                    if not content:
                        raise RuntimeError(f"Ollama returned empty content: {raw[:500]}")
                    return content

                chunks: List[str] = []
                for line in resp:
                    line = line.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    piece = data.get("message", {}).get("content", "")
                    if piece:
                        chunks.append(piece)
                        if on_token:
                            on_token(piece)
                        else:
                            sys.stdout.write(piece)
                            sys.stdout.flush()
                    if data.get("done"):
                        break
                content = "".join(chunks)
                if not content:
                    raise RuntimeError("Ollama stream finished with empty content")
                if on_token is None:
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                return content
        except Exception as e:
            raise RuntimeError(f"Failed to call Ollama at {url}: {e}") from e
