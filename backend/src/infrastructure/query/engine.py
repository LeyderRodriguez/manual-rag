"""Query engine factories.

Two modes:
- build_full_engine: flat vector search across all documents (no filter, no router LLM call)
- build_manufacturer_engine: vector search scoped to one manufacturer

SourceAttributionPostprocessor prepends [Source | Page] to each node's text
so the LLM receives attributed context and can cite sources precisely.
"""

import os

from llama_index.core import VectorStoreIndex
from llama_index.core.postprocessor import SimilarityPostprocessor
from llama_index.core.postprocessor.types import BaseNodePostprocessor
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.core.response_synthesizers import get_response_synthesizer
from llama_index.core.retrievers import VectorIndexRetriever
from llama_index.core.schema import NodeWithScore, QueryBundle
from llama_index.core.vector_stores.types import MetadataFilter, MetadataFilters
from llama_index.llms.groq import Groq
from llama_index.postprocessor.sbert_rerank import SentenceTransformerRerank

from src.infrastructure.query.prompts import PERMISSIVE, STRICT

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
_TEMPERATURE = 0.1
_MAX_TOKENS = 1024
_RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
_RERANK_TOP_N = 3
_RETRIEVE_K = 10  # retrieve more, rerank down to _RERANK_TOP_N
_SYSTEM_PROMPT = (
    "You are a technical assistant for industrial equipment manuals. "
    "Always respond in the same language as the user's question, "
    "regardless of the language of the retrieved context."
)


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
            # new dict — avoids mutating cached node metadata in place
            node_with_score.node.metadata = {**meta, "_original_text": node_with_score.node.text}
            node_with_score.node.text = (
                f"[{i}] Source: {doc_id} | Page: {page}\n"
                + node_with_score.node.text
            )
        return nodes


def _build_engine(
    index: VectorStoreIndex,
    k: int,
    permissive: bool,
    model: str,
    filters: MetadataFilters | None = None,
) -> RetrieverQueryEngine:
    llm = Groq(
        model=model,
        api_key=os.environ["GROQ_API_KEY"],
        temperature=_TEMPERATURE,
        max_tokens=_MAX_TOKENS,
        system_prompt=_SYSTEM_PROMPT,
    )
    retriever = VectorIndexRetriever(
        index=index,
        similarity_top_k=k,
        filters=filters,
    )
    synthesizer = get_response_synthesizer(
        llm=llm,
        text_qa_template=PERMISSIVE if permissive else STRICT,
        response_mode="compact",
    )
    return RetrieverQueryEngine(
        retriever=retriever,
        response_synthesizer=synthesizer,
        node_postprocessors=[
            SimilarityPostprocessor(similarity_cutoff=0.4),
            SentenceTransformerRerank(model=_RERANKER_MODEL, top_n=_RERANK_TOP_N),
            SourceAttributionPostprocessor(),
        ],
    )


def build_full_engine(
    index: VectorStoreIndex,
    k: int = _RETRIEVE_K,
    permissive: bool = False,
    model: str = DEFAULT_MODEL,
) -> RetrieverQueryEngine:
    """Flat vector search across all documents — no filter, no router LLM call."""
    return _build_engine(index=index, k=k, permissive=permissive, model=model)


def build_manufacturer_engine(
    index: VectorStoreIndex,
    manufacturer: str,
    k: int = _RETRIEVE_K,
    permissive: bool = False,
    model: str = DEFAULT_MODEL,
) -> RetrieverQueryEngine:
    """Vector search scoped to one manufacturer — no router LLM call."""
    filters = MetadataFilters(
        filters=[MetadataFilter(key="manufacturer", value=manufacturer.lower())]
    )
    return _build_engine(index=index, k=k, permissive=permissive, model=model, filters=filters)
