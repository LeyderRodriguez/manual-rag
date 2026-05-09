from sentence_transformers import SentenceTransformer

from src.core.base import BaseEmbedder, ChunkResult, EmbeddedChunk, EmbeddingResult

MODEL_ID = "intfloat/multilingual-e5-small"
DEFAULT_BATCH_SIZE = 32


class E5Embedder(BaseEmbedder):
    """Embedder backed by intfloat/multilingual-e5-small.

    Requires "passage: " prefix on indexed text and "query: " on queries —
    handled here for passages; callers must apply the query prefix themselves.
    """

    def __init__(
        self,
        model_id: str = MODEL_ID,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        self.model_id = model_id
        self.batch_size = batch_size
        self._model: SentenceTransformer | None = None

    @property
    def model(self) -> SentenceTransformer:
        if self._model is None:
            self._model = SentenceTransformer(self.model_id)
        return self._model

    def embed(self, chunk_result: ChunkResult) -> EmbeddingResult:
        texts = [f"passage: {c.text}" for c in chunk_result.chunks]
        vectors = self.model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        embedded = [
            EmbeddedChunk(chunk=chunk, vector=vec.tolist())
            for chunk, vec in zip(chunk_result.chunks, vectors)
        ]
        return EmbeddingResult(
            source_path=chunk_result.source_path,
            model_name=self.model_id,
            embedded_chunks=embedded,
        )

    def embed_query(self, query: str) -> list[float]:
        vec = self.model.encode(
            f"query: {query}",
            normalize_embeddings=True,
        )
        return vec.tolist()
