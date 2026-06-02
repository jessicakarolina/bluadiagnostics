"""RAG — Etapa 4: Retriever.

Integra chunking, embeddings e vector store em um componente que indexa a base
de conhecimento e expoe `buscar(consulta, top_k)`. E o ponto consumido pelo
agente de triagem e pela tool `buscar_protocolo_clinico`.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import RAG
from .chunking import carregar_base
from .embeddings import get_embedder
from .vector_store import get_vector_store


@dataclass
class DocRecuperado:
    texto: str
    score: float
    metadata: dict


class Retriever:
    def __init__(self) -> None:
        self._embedder = get_embedder()
        self._store = get_vector_store()
        self._indexado = False

    def indexar(self) -> int:
        """Carrega a base, gera embeddings e popula o vector store. Idempotente."""
        if self._indexado:
            return 0
        chunks = carregar_base()
        textos = [c.texto for c in chunks]
        metadados = [c.metadata for c in chunks]
        ids = [f"{m['fonte']}#{m['chunk_index']}" for m in metadados]
        embeddings = self._embedder.encode(textos)
        self._store.adicionar(ids, embeddings, textos, metadados)
        self._indexado = True
        return len(chunks)

    def buscar(self, consulta: str, top_k: int | None = None) -> list[DocRecuperado]:
        """Retorna os top_k trechos mais relevantes para a consulta."""
        if not self._indexado:
            self.indexar()
        k = top_k or RAG.top_k
        q_emb = self._embedder.encode([consulta])[0]
        resultados = self._store.consultar(q_emb, k)
        return [DocRecuperado(r.texto, r.score, r.metadata) for r in resultados]

    @property
    def info(self) -> dict:
        return {"embedder": self._embedder.nome, "vector_store": self._store.nome, "top_k": RAG.top_k}


_RETRIEVER: Retriever | None = None


def get_retriever() -> Retriever:
    """Singleton do retriever (indexa sob demanda na primeira busca)."""
    global _RETRIEVER
    if _RETRIEVER is None:
        _RETRIEVER = Retriever()
    return _RETRIEVER
