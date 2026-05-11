"""Implementação Ollama de LLMProvider (chat).

Chama a API REST do Ollama diretamente via httpx — sem SDK extra.
Referência: https://github.com/ollama/ollama/blob/main/docs/api.md
"""
import httpx


class OllamaChatProvider:
    name = "ollama"

    def __init__(self, base_url: str, model: str, timeout: float = 120.0):
        if not base_url:
            raise ValueError("OLLAMA_BASE_URL não configurada.")
        if not model:
            raise ValueError("OLLAMA_CHAT_MODEL não configurado.")
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._client = httpx.Client(timeout=timeout)

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        history: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> str:
        messages: list[dict] = []
        if system:
            messages.append({"role": "system", "content": system})
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": prompt})

        resp = self._client.post(
            f"{self._base_url}/api/chat",
            json={
                "model": self._model,
                "messages": messages,
                "stream": False,
                "options": {"temperature": temperature},
            },
        )
        resp.raise_for_status()
        body = resp.json()
        return body.get("message", {}).get("content", "")
