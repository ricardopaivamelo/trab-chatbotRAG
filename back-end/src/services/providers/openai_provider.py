"""Implementações OpenAI de LLMProvider e EmbeddingsProvider."""
from openai import OpenAI


class OpenAIChatProvider:
    """Chat via OpenAI Chat Completions."""

    name = "openai"

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise ValueError("OPENAI_API_KEY não configurada.")
        self._client = OpenAI(api_key=api_key)
        self._model = model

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

        completion = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            temperature=temperature,
        )
        return completion.choices[0].message.content or ""


class OpenAIEmbeddingsProvider:
    """Embeddings via OpenAI Embeddings API."""

    name = "openai"

    def __init__(self, api_key: str, model: str, dimension: int):
        if not api_key:
            raise ValueError("OPENAI_API_KEY não configurada.")
        self._client = OpenAI(api_key=api_key)
        self._model = model
        self.dimension = dimension

    def embed(self, text: str) -> list[float]:
        result = self._client.embeddings.create(model=self._model, input=text)
        return result.data[0].embedding
