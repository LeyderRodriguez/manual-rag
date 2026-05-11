"""LLM-based metadata extraction from PDF technical manuals.

Uses a dedicated Groq client (separate model from query synthesis)
to extract manufacturer, equipment_type, language, title, and description
from a PDF's filename + sample pages.
"""

import json

import fitz

from src.infrastructure.llm.client import get_inference_llm

_PROMPT_TEMPLATE = """Given this PDF technical manual:

Filename: {filename}

Extracted text from pages 3-5:
{text}

Extract the following fields and return ONLY valid JSON.
No markdown, no explanation, no backticks.
- manufacturer: manufacturer name (lowercase, e.g. nachi, siemens, mindvision)
- equipment_type: type of equipment (e.g. robot, plc, camera, driver, protocol)
- language: ISO 639-1 code (en, es, de, fr, it, pt)
- title: short human-readable title (max 10 words)
- description: one-sentence summary of what this document covers

JSON:"""


def extract_text_from_pdf(pdf_path: str, start: int = 3, end: int = 5) -> str:
    """Extract plain text from a range of pages (1-indexed)."""
    doc = fitz.open(pdf_path)
    total = len(doc)
    actual_start = max(0, start - 1)
    actual_end = min(total, end)
    if actual_start >= actual_end:
        actual_start = 0
        actual_end = min(total, 3)
    texts: list[str] = []
    for i in range(actual_start, actual_end):
        page = doc[i]
        text = page.get_text().strip()
        if text:
            texts.append(text)
    doc.close()
    return "\n\n".join(texts)


def infer_metadata(
    filename: str, text_pages: str, max_chars: int = 3000
) -> dict | None:
    """Call LLM to extract structured metadata from a PDF.

    Args:
        filename: PDF filename (used as hint for the LLM).
        text_pages: extracted plain text from the PDF.
        max_chars: maximum characters to send to the LLM (default 3000).

    Returns parsed JSON dict with keys:
      manufacturer, equipment_type, language, title, description

    Returns None if the LLM call fails or returns unparseable output.
    """
    llm = get_inference_llm()
    prompt = _PROMPT_TEMPLATE.format(
        filename=filename,
        text=text_pages[:max_chars],
    )

    try:
        response = llm.complete(prompt)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("LLM inference failed: %s", e)
        return None

    raw = response.text.strip()

    json_str = _extract_json(raw)
    if json_str is None:
        return None

    try:
        data = json.loads(json_str)
    except json.JSONDecodeError:
        return None

    required = {"manufacturer", "equipment_type", "language", "title"}
    missing = required - set(data.keys())
    if missing:
        return None

    data.setdefault("description", "")

    # Validate language format (ISO 639-1)
    lang = data.get("language", "").strip().lower()
    if len(lang) != 2 or not lang.isalpha():
        return None

    return data


def _extract_json(raw: str) -> str | None:
    """Extract a JSON object from LLM output (handles markdown fences)."""
    # Remove markdown code fences
    raw = raw.strip()
    if raw.startswith("```"):
        # Use rfind to find the LAST closing fence
        close_pos = raw[3:].rfind("```")
        if close_pos >= 0:
            raw = raw[3:][:close_pos].strip()
        else:
            raw = raw[3:].strip()
        # Strip optional language identifier
        if raw.startswith("json"):
            raw = raw[4:].strip()

    # Try direct parse
    try:
        json.loads(raw)
        return raw
    except json.JSONDecodeError:
        pass

    # Try to find {...} block
    brace_start = raw.find("{")
    brace_end = raw.rfind("}")
    if brace_start >= 0 and brace_end > brace_start:
        candidate = raw[brace_start : brace_end + 1]
        try:
            json.loads(candidate)
            return candidate
        except json.JSONDecodeError:
            pass

    return None
