"""Shared Groq client factory for non-query LLM calls (metadata extraction, etc.).

Keeps the Groq instantiation pattern in one place instead of duplicating
os.environ["GROQ_API_KEY"] across modules. Query synthesis still creates
its own client in engine.py (different config: temperature, system prompt).
"""

import os

from dotenv import load_dotenv
from llama_index.llms.groq import Groq

load_dotenv()

DEFAULT_INFERENCE_MODEL = "llama-3.1-8b-instant"
"""8b model is sufficient for structured metadata extraction (classification,
not multi-hop reasoning). Faster = lower latency for the interactive flow."""


def get_inference_llm() -> Groq:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY is not set. "
            "Create a .env file with GROQ_API_KEY=your_key or export it."
        )
    model = os.getenv("INFERENCE_MODEL", DEFAULT_INFERENCE_MODEL)
    return Groq(
        model=model,
        api_key=api_key,
        temperature=0.0,
        max_tokens=512,
    )
