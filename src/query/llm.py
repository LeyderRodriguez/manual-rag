import os

from groq import Groq

from src.core.base import BaseLLM, Chunk, LLMResponse
from src.query.prompts import PROMPT_STRICT

DEFAULT_MODEL = "llama-3.3-70b-versatile"
DEFAULT_TEMPERATURE = 0.1
DEFAULT_MAX_TOKENS = 512


def _build_user_message(question: str, chunks: list[Chunk]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, 1):
        parts.append(
            f"[{i}] Source: {chunk.source_path.name}  Pages: {chunk.page_start}-{chunk.page_end}\n"
            f"{chunk.text}"
        )
    context = "\n\n".join(parts)
    return f"Context:\n{context}\n\nQuestion: {question}"


class GroqLLM(BaseLLM):
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        temperature: float = DEFAULT_TEMPERATURE,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        system_prompt: str = PROMPT_STRICT,
        api_key: str | None = None,
    ) -> None:
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.system_prompt = system_prompt
        self._client = Groq(api_key=api_key or os.environ["GROQ_API_KEY"])

    def generate(self, question: str, chunks: list[Chunk]) -> LLMResponse:
        user_msg = _build_user_message(question, chunks)
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_msg},
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        answer = response.choices[0].message.content.strip()
        sources = [
            f"{c.source_path.name} p.{c.page_start}-{c.page_end}" for c in chunks
        ]
        return LLMResponse(answer=answer, sources=sources, model=self.model)
