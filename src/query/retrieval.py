from src.core.base import BaseEmbedder, BaseVectorStore, Chunk


class Retriever:
    def __init__(
        self,
        store: BaseVectorStore,
        embedder: BaseEmbedder,
        k: int = 3,
    ) -> None:
        self.store = store
        self.embedder = embedder
        self.k = k

    def retrieve(self, question: str) -> list[Chunk]:
        vector = self.embedder.embed_query(question)
        return self.store.query(vector, k=self.k)
