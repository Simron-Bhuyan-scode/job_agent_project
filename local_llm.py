"""Local-only Ollama client for structured, evidence-grounded candidate extraction."""
import json
import os
import requests

DEFAULT_MODEL = "qwen3.5:4b"
DEFAULT_URL = "http://127.0.0.1:11434"

PROFILE_SCHEMA = {
    "type": "object",
    "properties": {
        "facts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "category": {"type": "string"},
                    "field": {"type": "string"},
                    "value": {"type": "string"},
                    "evidence": {"type": "string"}
                },
                "required": ["category", "field", "value", "evidence"]
            }
        }
    },
    "required": ["facts"]
}

class OllamaError(RuntimeError):
    pass

class LocalLLM:
    def __init__(self, model=None, base_url=None, timeout=None):
        self.model = model or os.getenv("OLLAMA_MODEL", DEFAULT_MODEL)
        self.base_url = (base_url or os.getenv("OLLAMA_HOST", DEFAULT_URL)).rstrip("/")
        self.timeout = timeout or int(os.getenv("OLLAMA_TIMEOUT", "600"))

    def chat_json(self, system, prompt, schema=None):
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt}
            ],
            "stream": False,
            "format": schema or "json",
            "think": False,
            "options": {"temperature": 0, "num_predict": 1200}
        }
        try:
            response = requests.post(
                self.base_url + "/api/chat", json=payload, timeout=self.timeout
            )
            response.raise_for_status()
            body = response.json()
            content = body.get("message", {}).get("content", "")
            if not content:
                raise OllamaError("Ollama returned an empty response.")
            try:
                return json.loads(content)
            except json.JSONDecodeError as exc:
                raise OllamaError("Ollama response was not valid JSON.") from exc
        except requests.Timeout as exc:
            raise OllamaError(
                f"Local model request timed out after {self.timeout}s. "
                "The model may still be loading or the prompt may be too large. "
                "Retry after Ollama finishes loading."
            ) from exc
        except requests.RequestException as exc:
            raise OllamaError(
                "Cannot reach local Ollama. Start Ollama and confirm the configured "
                "model is installed. Details: " + str(exc)
            ) from exc
