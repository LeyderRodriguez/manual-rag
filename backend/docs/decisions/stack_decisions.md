# Stack Decisions

Consolidated record of all architectural choices for the RAG pipeline.

---

## PDF Extraction

**Decision:** `PyMuPDFReader` (LlamaIndex) — single extractor, no fallback.

Fast and accurate for digital PDFs. The previous hybrid approach (pymupdf → pdfplumber fallback) is no longer needed since LlamaIndex's `SimpleDirectoryReader` manages extraction. 3 pages across all manuals remain unextractable (pure image scans — would need OCR).

`source` metadata key is reserved by PyMuPDFReader for the page number. Use `doc_id` for the document identifier.

---

## Chunking

**Decision:** `SentenceSplitter(chunk_size=512, chunk_overlap=51)`

Token-aware, sentence-boundary-respecting chunker. 512 tokens chosen over 400 for short documents (OPC UA, 9 pages) to provide enough semantic density to compete against large documents (Siemens, 2098 chunks) in cosine similarity.

Benchmark: Hit@3 = 18-19/20 (S4 is a consistent miss at k=3, hits at k=5 — ranking issue).

---

## Embeddings

**Decision:** `HuggingFaceEmbedding("intfloat/multilingual-e5-small")` — 384 dims.

Same model as v1.0. Required prefixes: `"passage: "` for indexed text, `"query: "` for queries at retrieval time. 46× faster than bge-m3 with identical quality. 117 MB, smallest ChromaDB index footprint.

---

## Vector Store

**Decision:** ChromaDB — single `manuals` collection, cosine distance.

Metadata schema per chunk:
- `source` = page number (int, set by PyMuPDFReader)
- `doc_id` = document identifier (str, e.g. `nachi_robot_maintenance_cfds_v3_en`)
- `manufacturer` = one of: `nachi`, `siemens`, `mindvision`
- `equipment_type` = one of: `robot`, `plc`, `camera`
- `language` = one of: `en`, `es`, `de`

---

## Retrieval

**Decision:** `VectorIndexAutoRetriever`

Makes one LLM call before retrieval to infer `manufacturer`/`equipment_type`/`language` metadata filters from the question. Fixes cross-document imbalance (Siemens 2098 chunks vs Nachi 34). Evaluation benchmark uses `VectorIndexRetriever` directly (no filters) to measure base retrieval quality independently.

---

## LLM

**Decision:** `llama-3.3-70b-versatile` via Groq API.

Override with `GROQ_MODEL` env var or `--model` flag. Use `llama-3.1-8b-instant` when hitting rate limits. Temperature 0.1 for factual/deterministic answers.

---

## Prompts

**Decision:** YAML file (`src/query/prompts.yaml`), loaded by `src/query/prompts.py` into LlamaIndex `PromptTemplate` objects.

Two modes: `STRICT` (answer only from context) and `PERMISSIVE` (supplement with LLM knowledge if needed, with explicit disclaimer). Mode selected via `--permissive` CLI flag.

---

## Citations

**Decision:** Programmatic from `response.source_nodes` metadata.

`doc_id` + `source` (page) extracted after synthesis. The LLM does not generate citations — they are assembled from the retrieved node metadata.
