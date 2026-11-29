"""HTTP client for the local llama.cpp OpenAI-compatible API."""
from __future__ import annotations
import json
import urllib.error
import urllib.request
from time import perf_counter


class LlamaCppProvider:
    def __init__(self, settings: dict):
        self.base_url = f"http://{settings['host']}:{int(settings['port'])}/v1"
        self.timeout = max(10, int(settings.get("requestTimeoutSeconds", 180)))

    def _request(self, path: str, payload: dict | None = None) -> dict:
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"} if data is not None else {},
            method="POST" if data is not None else "GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")[:1000]
            raise RuntimeError(f"llama.cpp HTTP {error.code}: {detail}") from error
        except (OSError, urllib.error.URLError, json.JSONDecodeError) as error:
            raise RuntimeError(f"Cannot communicate with llama.cpp at {self.base_url}: {error}") from error

    def models(self) -> list[str]:
        result = self._request("/models")
        return [item["id"] for item in result.get("data", []) if item.get("id")]

    def translate(self, model: str, prompt: str, source_code: str, target_code: str,
                  temperature: float, max_tokens: int) -> dict:
        started = perf_counter()
        result = self._request("/chat/completions", {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "chat_template_kwargs": {
                "source_lang_code": source_code,
                "target_lang_code": target_code,
            },
            "temperature": float(temperature),
            "max_tokens": int(max_tokens),
            "stream": False,
        })
        content = (result.get("choices") or [{}])[0].get("message", {}).get("content", "")
        if isinstance(content, list):
            content = "".join(
                item.get("text", "") for item in content
                if isinstance(item, dict) and (item.get("type") == "text" or "text" in item)
            )
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("llama.cpp returned an empty or unsupported message.content value.")
        usage = result.get("usage") or {}
        return {
            "text": content.strip(), "model": result.get("model") or model,
            "elapsedMs": round((perf_counter() - started) * 1000),
            "promptTokens": usage.get("prompt_tokens"),
            "outputTokens": usage.get("completion_tokens"),
        }
