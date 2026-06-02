"""RAG — Etapa 2: Embeddings.

Duas estrategias intercambiaveis (escolhidas por `BLUA_EMBEDDING_BACKEND`):

  - "sentence-transformers": modelo local gratuito (all-MiniLM-L6-v2). Melhor
    qualidade semantica; escolha recomendada (e 100% local, sem custo de API).
  - "hashing": embedder deterministico puro-numpy (bag-of-hashed-ngrams). Nao
    precisa de nenhuma dependencia externa nem download de modelo, garantindo
    que o pipeline RAG rode em qualquer ambiente de correcao.

Em "auto", tenta sentence-transformers e cai para hashing se indisponivel.
Trade-off documentado no relatorio: o hashing perde recall semantico (casa por
sobreposicao lexical), mas mantem o pipeline reproduzivel offline.
"""
from __future__ import annotations

import hashlib
import re

import numpy as np

from ..config import RAG


class BaseEmbedder:
    dim: int
    nome: str

    def encode(self, textos: list[str]) -> np.ndarray:
        raise NotImplementedError


class HashingEmbedder(BaseEmbedder):
    """Embedder deterministico baseado em hashing de n-gramas de palavras."""

    nome = "hashing"

    def __init__(self, dim: int = 512) -> None:
        self.dim = dim

    def _tokens(self, texto: str) -> list[str]:
        texto = texto.lower()
        palavras = re.findall(r"[a-zaaeeiooou0-9çãâáàéêíóôõúü]+", texto)
        # unigramas + bigramas
        bigramas = [f"{palavras[i]}_{palavras[i+1]}" for i in range(len(palavras) - 1)]
        return palavras + bigramas

    def encode(self, textos: list[str]) -> np.ndarray:
        vetores = np.zeros((len(textos), self.dim), dtype=np.float32)
        for i, texto in enumerate(textos):
            for tok in self._tokens(texto):
                h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
                idx = h % self.dim
                sinal = 1.0 if (h // self.dim) % 2 == 0 else -1.0
                vetores[i, idx] += sinal
            norma = np.linalg.norm(vetores[i])
            if norma > 0:
                vetores[i] /= norma
        return vetores


class SentenceTransformerEmbedder(BaseEmbedder):
    """Wrapper sobre sentence-transformers (modelo local gratuito)."""

    nome = "sentence-transformers"

    def __init__(self, modelo: str) -> None:
        from sentence_transformers import SentenceTransformer  # import tardio

        self._model = SentenceTransformer(modelo)
        self.dim = self._model.get_sentence_embedding_dimension()

    def encode(self, textos: list[str]) -> np.ndarray:
        emb = self._model.encode(textos, normalize_embeddings=True, convert_to_numpy=True)
        return emb.astype(np.float32)


_CACHE: dict[str, BaseEmbedder] = {}


def get_embedder() -> BaseEmbedder:
    """Retorna o embedder configurado (com cache), com fallback automatico."""
    backend = RAG.embedding_backend.lower()
    if backend in _CACHE:
        return _CACHE[backend]

    embedder: BaseEmbedder
    if backend in ("sentence-transformers", "auto"):
        try:
            embedder = SentenceTransformerEmbedder(RAG.embedding_model)
        except Exception:
            if backend == "sentence-transformers":
                raise
            embedder = HashingEmbedder()  # fallback em modo auto
    elif backend == "hashing":
        embedder = HashingEmbedder()
    else:
        raise ValueError(f"Embedding backend desconhecido: {backend!r}")

    _CACHE[backend] = embedder
    return embedder
