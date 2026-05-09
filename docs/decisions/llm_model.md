# LLM Model — Decision Log

**Date:** 2026-05-09  
**Phase:** Query 2.2 — LLM generation layer  
**Decision:** `llama-3.3-70b-versatile` via Groq API

---

## Context

Generation layer for the RAG query pipeline. Input: question + top-K retrieved chunks. Output: natural language answer with source citations.

Requirements:
- Multilingual: questions in EN, ES, DE against manuals in EN, ES, DE
- Respond in the same language as the question (cross-lingual: ES question → EN chunk → ES answer)
- Cite sources explicitly (`[source, p.X-Y]`)
- Say "not enough information" rather than hallucinate when context is insufficient

## Evaluated models (Groq API)

All models evaluated with the same 6 Q&A pairs, same retrieved chunks (k=3), same system prompt, same temperature (0.1).

| Model | Latency (avg) | Language compliance | Citation quality | Issues |
|---|---|---|---|---|
| `llama-3.1-8b-instant` | 0.3–1.3s | ✅ | Verbose but correct | None |
| **`llama-3.3-70b-versatile`** | **0.4–1.0s** | **✅** | **Clean, concise** | **None** |
| `llama-4-scout-17b-16e-instruct` | 0.4–1.2s | ✅ | Good | None |
| `qwen3-32b` | 7.8–13.1s | ✅ | Good | `<think>` tags exposed to user, answers cut off at token limit |

## Why each was eliminated

**qwen3-32b** — exposes chain-of-thought `<think>` blocks verbatim in the response. Requires special filtering or disabling thinking mode. Also 7–13s latency and answers truncated at `max_tokens=512` due to thinking consuming the budget. Not suitable without additional configuration.

**llama-3.1-8b-instant** — correct output but citation formatting is more verbose (lists each source on a separate line). Quality gap on complex questions is noticeable vs 70b.

**llama-4-scout-17b** — comparable quality to 70b but no advantage justifies choosing it over the established 70b model.

## Why llama-3.3-70b-versatile wins

- Best response quality across all 6 pairs
- Concise, well-structured answers
- Clean citation format: `[source, p.X-Y]`
- Correctly says "information not available" when context is insufficient (siemens_q4)
- Comparable latency to the 8b model on Groq's infrastructure
- Language compliance: responded correctly in EN, ES, and DE for each respective question

## Known limitation — retrieval gap at k=3

`siemens_q4` (nesting depth) was answered correctly as "not in context" — all models. Root cause: with 1495 Siemens chunks in the index, the specific chunk (which ranked #1 in the single-doc eval) did not make the top-3 in the full multi-document search. **k=3 may be too low for precise technical queries.** Revisit with k=5 when evaluating retrieval quality end-to-end.

## Design decisions

**Language instruction in system prompt** — "Respond in the same language as the question" handles cross-lingual retrieval transparently. The semantic search already works across languages (e5-small); the LLM handles translation in the answer.

**Temperature 0.1** — technical manuals require factual, deterministic answers. Low temperature reduces hallucination risk.

**Swappable via env** — `GROQ_MODEL` env var allows overriding the model without code changes. `BaseLLM` contract ensures any future implementation (Claude API, Ollama, OpenAI) is a drop-in replacement.

## Reproducibility

```bash
# Requires populated vectorstore (run_ingest.py first)
PYTHONPATH=. uv run python scripts/eval_llm.py

# Single query
PYTHONPATH=. uv run python scripts/run_query.py "your question here"
PYTHONPATH=. uv run python scripts/run_query.py "your question" --k 5 --show-chunks
```
