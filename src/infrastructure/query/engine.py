"""Query engine — LlamaIndex RetrieverQueryEngine with metadata filtering.

Builds a RetrieverQueryEngine using VectorIndexAutoRetriever so that
metadata filters (manufacturer, equipment_type, language) are inferred
automatically from each question via a fast LLM call before retrieval.

SourceAttributionPostprocessor prepends [Source | Page] to each node's
text so the LLM receives attributed context and can locate answers precisely.
"""

import os

from llama_index.core import VectorStoreIndex
from llama_index.core.postprocessor import SimilarityPostprocessor
from llama_index.core.postprocessor.types import BaseNodePostprocessor
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.core.response_synthesizers import get_response_synthesizer
from llama_index.core.retrievers import VectorIndexAutoRetriever
from llama_index.core.schema import NodeWithScore, QueryBundle
from llama_index.core.vector_stores.types import MetadataInfo, VectorStoreInfo
from llama_index.llms.groq import Groq

from src.infrastructure.query.prompts import PERMISSIVE, STRICT

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
_TEMPERATURE = 0.1
_MAX_TOKENS = 1024
_SYSTEM_PROMPT = (
    "You are a technical assistant for industrial equipment manuals. "
    "Always respond in the same language as the user's question, "
    "regardless of the language of the retrieved context."
)

_VECTOR_STORE_INFO = VectorStoreInfo(
    content_info=(
        "Technical manuals for industrial equipment: robots (Nachi CFDs controller), "
        "PLCs (Siemens S7-1200), cameras (MindVision/Daheng Imaging), and "
        "OPC UA connectivity for Nachi robot controllers."
    ),
    metadata_info=[
        MetadataInfo(
            name="manufacturer",
            type="str",
            description=(
                "Equipment manufacturer. One of: nachi (robots, OPC UA), "
                "siemens (S7-1200 PLC), mindvision (cameras)."
            ),
        ),
        MetadataInfo(
            name="equipment_type",
            type="str",
            description="Type of equipment. One of: robot, plc, camera.",
        ),
        MetadataInfo(
            name="language",
            type="str",
            description=(
                "Language of the manual. One of: en (English), es (Spanish), de (German). "
                "Use this filter when the question targets a specific language manual."
            ),
        ),
    ],
)


class SourceAttributionPostprocessor(BaseNodePostprocessor):
    """Prepend [Source | Page] header to each node's text before synthesis.

    Gives the LLM explicit chunk-level attribution so it can locate answers
    in the correct document and page, instead of receiving a flat context blob.
    Only runs during engine.query() — not during engine.retrieve() used for
    chunk display in --show-chunks mode.
    """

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
            # Preserve original text so callers (rag_service, RAGAS) get clean content
            meta["_original_text"] = node_with_score.node.text
            node_with_score.node.text = (
                f"[{i}] Source: {doc_id} | Page: {page}\n"
                + node_with_score.node.text
            )
        return nodes


def build_query_engine(
    index: VectorStoreIndex,
    k: int = 3,
    permissive: bool = False,
    model: str = DEFAULT_MODEL,
) -> RetrieverQueryEngine:
    """Build a RetrieverQueryEngine with auto metadata filtering.

    Uses VectorIndexAutoRetriever: one LLM call infers manufacturer/
    equipment_type/language filters from the question before retrieval.
    SourceAttributionPostprocessor adds per-chunk source headers for the LLM.
    """
    llm = Groq(
        model=model,
        api_key=os.environ["GROQ_API_KEY"],
        temperature=_TEMPERATURE,
        max_tokens=_MAX_TOKENS,
        system_prompt=_SYSTEM_PROMPT,
    )
    retriever = VectorIndexAutoRetriever(
        index=index,
        vector_store_info=_VECTOR_STORE_INFO,
        similarity_top_k=k,
        llm=llm,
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
            SourceAttributionPostprocessor(),
        ],
    )
