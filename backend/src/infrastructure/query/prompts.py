"""Prompt templates for the RAG query engine.

Templates are defined in prompts.yaml (same directory).
Import STRICT and PERMISSIVE for use in engine.py.
"""

from pathlib import Path

import yaml
from llama_index.core import PromptTemplate

_PROMPTS_PATH = Path(__file__).parent / "prompts.yaml"


def _load() -> dict[str, PromptTemplate]:
    try:
        raw = yaml.safe_load(_PROMPTS_PATH.read_text(encoding="utf-8"))
        return {key: PromptTemplate(value) for key, value in raw.items()}
    except FileNotFoundError:
        raise FileNotFoundError(
            f"Prompt templates not found at {_PROMPTS_PATH}. "
            "Ensure prompts.yaml exists alongside prompts.py."
        ) from None
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML in {_PROMPTS_PATH}: {e}") from e


_templates = _load()

STRICT: PromptTemplate = _templates["strict"]
PERMISSIVE: PromptTemplate = _templates["permissive"]
