"""RAG — Etapa 3: Vector store.

Interface comum com duas implementacoes intercambiaveis
(`BLUA_VECTOR_STORE`):

  - "chroma": ChromaDB persistente (escolha documentada do Challenge).
  - "numpy":  store em memoria com busca por cosseno (puro numpy). Zero
    dependencia externa; garante reprodutibilidade offline.

Em "auto", tenta Chroma e cai para numpy se indisponivel.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..config import RAG


@dataclass
class Resultado:
    texto: str
    score: float
    metadata: dict


class BaseVectorStore:
    nome: str

    def adicionar(self, ids, embeddings, textos, metadados) -> None:
        raise NotImplementedError

    def consultar(self, embedding: np.ndarray, top_k: int) -> list[Resultado]:
        raise NotImplementedError


class NumpyVectorStore(BaseVectorStore):
    """Store em memoria; similaridade por produto interno (vetores normalizados)."""

    nome = "numpy"

    def __init__(self) -> None:
        self._emb: np.ndarray | None = None
        self._textos: list[str] = []
        self._meta: list[dict] = []

    def adicionar(self, ids, embeddings, textos, metadados) -> None:
        emb = np.asarray(embeddings, dtype=np.float32)
        self._emb = emb if self._emb is None else np.vstack([self._emb, emb])
        self._textos.extend(textos)
        self._meta.extend(metadados)

    def consultar(self, embedding, top_k):
        if self._emb is None or len(self._textos) == 0:
            return []
        q = np.asarray(embedding, dtype=np.float32).reshape(-1)
        scores = self._emb @ q  # cosseno (vetores ja normalizados)
        idx = np.argsort(-scores)[:top_k]
        return [Resultado(self._textos[i], float(scores[i]), self._meta[i]) for i in idx]


class ChromaVectorStore(BaseVectorStore):
    """Wrapper sobre ChromaDB (persistente)."""

    nome = "chroma"

    def __init__(self, persist_dir: str) -> None:
        import chromadb  # import tardio

        self._client = chromadb.PersistentClient(path=persist_dir)
        self._col = self._client.get_or_create_collection(
            name="bluadiagnostics_kb", metadata={"hnsw:space": "cosine"}
        )

    def adicionar(self, ids, embeddings, textos, metadados) -> None:
        self._col.upsert(
            ids=list(ids),
            embeddings=[e.tolist() for e in embeddings],
            documents=list(textos),
            metadatas=list(metadados),
        )

    def consultar(self, embedding, top_k):
        res = self._col.query(query_embeddings=[np.asarray(embedding).tolist()], n_results=top_k)
        saida = []
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        for doc, meta, dist in zip(docs, metas, dists):
            saida.append(Resultado(doc, 1.0 - float(dist), meta))  # cosine distance -> similaridade
        return saida


def get_vector_store() -> BaseVectorStore:
    """Instancia o vector store configurado, com fallback automatico."""
    backend = RAG.vector_store_backend.lower()
    if backend in ("chroma", "auto"):
        try:
            return ChromaVectorStore(RAG.persist_dir)
        except Exception:
            if backend == "chroma":
                raise
            return NumpyVectorStore()
    if backend == "numpy":
        return NumpyVectorStore()
    raise ValueError(f"Vector store desconhecido: {backend!r}")
