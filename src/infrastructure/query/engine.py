"""Query engine — RouterQueryEngine with one tool per document.

Each document in the catalog gets its own RetrieverQueryEngine with a
pre-applied doc_id filter on the shared ChromaDB collection.
LLMMultiSelector picks the right doc(s) from TOC-enriched descriptions —
no ambiguous manufacturer-level grouping needed.

Tool descriptions are built from catalog metadata + TOC section titles
extracted at ingest time (storage/toc_cache.json). If the cache is absent
the system falls back to catalog descriptions only — no crash.

SourceAttributionPostprocessor prepends [Source | Page] to each node's
text so the LLM receives attributed context and can locate answers precisely.
"""

import json
import os
from pathlib import Path

from llama_index.core import VectorStoreIndex
from llama_index.core.postprocessor import SimilarityPostprocessor
from llama_index.core.postprocessor.types import BaseNodePostprocessor
from llama_index.core.query_engine import RetrieverQueryEngine, RouterQueryEngine
from llama_index.core.response_synthesizers import get_response_synthesizer
from llama_index.core.retrievers import VectorIndexRetriever
from llama_index.core.schema import NodeWithScore, QueryBundle
from llama_index.core.selectors import LLMMultiSelector
from llama_index.core.tools import QueryEngineTool
from llama_index.core.vector_stores.types import MetadataFilter, MetadataFilters
from llama_index.llms.groq import Groq

from src.infrastructure.query.prompts import PERMISSIVE, STRICT

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
_ROUTER_MODEL = os.getenv("GROQ_ROUTER_MODEL", "qwen/qwen3-32b")
_TEMPERATURE = 0.1
_MAX_TOKENS = 1024
_SYSTEM_PROMPT = (
    "You are a technical assistant for industrial equipment manuals. "
    "Always respond in the same language as the user's question, "
    "regardless of the language of the retrieved context."
)

_CATALOG_PATH = Path("data/_metadata/index.json")
_TOC_CACHE_FILENAME = "toc_cache.json"


def _load_catalog() -> list[dict]:
    return json.loads(_CATALOG_PATH.read_text())["manuals"]


def _load_toc_cache(storage_path: Path) -> dict[str, list[str]]:
    cache_path = storage_path / _TOC_CACHE_FILENAME
    if cache_path.exists():
        return json.loads(cache_path.read_text())
    return {}


def _doc_description(entry: dict, toc_sections: list[str]) -> str:
    manufacturer = entry["manufacturer"]
    equipment = entry["equipment_type"]
    lang = entry["language"]
    desc = entry["description"]
    base = f"[{manufacturer} | {equipment} | lang:{lang}] {desc}"
    if toc_sections:
        topics = ", ".join(toc_sections[:15])
        base += f" Sections: {topics}."
    return base


class SourceAttributionPostprocessor(BaseNodePostprocessor):
    """Prepend [Source | Page] header to each node's text before synthesis."""

    @classmethod
    def class_name(cls) -> str:
        return "SourceAttributionPostprocessor"

    def _postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_bundle: QueryBundle | None = None,
    ) -> list[NodeWithScore]:
        for i, node_with_score in enumerate(nodes, 1):
            meta = node_with_score.node.metadata
            doc_id = meta.get("doc_id", "unknown")
            page = meta.get("source", "?")
            meta["_original_text"] = node_with_score.node.text
            node_with_score.node.text = (
                f"[{i}] Source: {doc_id} | Page: {page}\n"
                + node_with_score.node.text
            )
        return nodes


def _build_doc_tool(
    entry: dict,
    toc_sections: list[str],
    index: VectorStoreIndex,
    synthesis_llm: Groq,
    k: int,
    permissive: bool,
) -> QueryEngineTool:
    """Build one RetrieverQueryEngine filtered to a single document."""
    retriever = VectorIndexRetriever(
        index=index,
        similarity_top_k=k,
        filters=MetadataFilters(
            filters=[MetadataFilter(key="source_doc", value=entry["id"])]
        ),
    )
    synthesizer = get_response_synthesizer(
        llm=synthesis_llm,
        text_qa_template=PERMISSIVE if permissive else STRICT,
        response_mode="compact",
    )
    engine = RetrieverQueryEngine(
        retriever=retriever,
        response_synthesizer=synthesizer,
        node_postprocessors=[
            SimilarityPostprocessor(similarity_cutoff=0.4),
            SourceAttributionPostprocessor(),
        ],
    )
    return QueryEngineTool.from_defaults(
        query_engine=engine,
        name=entry["id"].replace("-", "_"),
        description=_doc_description(entry, toc_sections),
    )


def build_manufacturer_engine(
    index: VectorStoreIndex,
    manufacturer: str,
    k: int = 3,
    permissive: bool = False,
    model: str = DEFAULT_MODEL,
) -> RetrieverQueryEngine:
    """Build a single RetrieverQueryEngine scoped to one manufacturer.

    Used when the user pre-selects a manufacturer — no router LLM call needed.
    Vector search runs across all docs of that manufacturer.
    """
    synthesis_llm = Groq(
        model=model,
        api_key=os.environ["GROQ_API_KEY"],
        temperature=_TEMPERATURE,
        max_tokens=_MAX_TOKENS,
        system_prompt=_SYSTEM_PROMPT,
    )
    retriever = VectorIndexRetriever(
        index=index,
        similarity_top_k=k,
        filters=MetadataFilters(
            filters=[MetadataFilter(key="manufacturer", value=manufacturer)]
        ),
    )
    synthesizer = get_response_synthesizer(
        llm=synthesis_llm,
        text_qa_template=PERMISSIVE if permissive else STRICT,
        response_mode="compact",
    )
    return RetrieverQueryEngine(
        retriever=retriever,
        response_synthesizer=synthesizer,
        node_postprocessors=[
            SimilarityPostprocessor(similarity_cutoff=0.4),
            SourceAttributionPostprocessor(),
        ],
    )


def build_router_engine(
    index: VectorStoreIndex,
    storage_path: Path,
    k: int = 3,
    permissive: bool = False,
    model: str = DEFAULT_MODEL,
) -> RouterQueryEngine:
    """Build a RouterQueryEngine with one tool per document.

    LLMMultiSelector picks which doc(s) to query based on TOC-enriched
    descriptions. Each tool queries the shared ChromaDB index with a
    pre-applied doc_id filter — precise and scalable to 40+ documents.
    """
    router_llm = Groq(
        model=_ROUTER_MODEL,
        api_key=os.environ["GROQ_API_KEY"],
        temperature=0.0,
    )
    synthesis_llm = Groq(
        model=model,
        api_key=os.environ["GROQ_API_KEY"],
        temperature=_TEMPERATURE,
        max_tokens=_MAX_TOKENS,
        system_prompt=_SYSTEM_PROMPT,
    )

    catalog = _load_catalog()
    toc_cache = _load_toc_cache(storage_path)

    tools = [
        _build_doc_tool(
            entry=entry,
            toc_sections=toc_cache.get(entry["id"], []),
            index=index,
            synthesis_llm=synthesis_llm,
            k=k,
            permissive=permissive,
        )
        for entry in catalog
    ]

    return RouterQueryEngine(
        selector=LLMMultiSelector.from_defaults(llm=router_llm),
        query_engine_tools=tools,
        llm=synthesis_llm,
        verbose=False,
    )
