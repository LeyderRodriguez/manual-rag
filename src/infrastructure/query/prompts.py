"""Prompt templates for the RAG query engine.

Templates are defined in prompts.yaml (same directory).
Import STRICT and PERMISSIVE for use in engine.py.
"""

from pathlib import Path

import yaml
from llama_index.core import PromptTemplate

_PROMPTS_PATH = Path(__file__).parent / "prompts.yaml"


def _load() -> dict[str, PromptTemplate]:
    raw = yaml.safe_load(_PROMPTS_PATH.read_text(encoding="utf-8"))
    return {key: PromptTemplate(value) for key, value in raw.items()}


_templates = _load()

STRICT: PromptTemplate = _templates["strict"]
PERMISSIVE: PromptTemplate = _templates["permissive"]
