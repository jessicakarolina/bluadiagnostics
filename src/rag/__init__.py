"""Pipeline RAG do BluaDiagnostics: chunking -> embeddings -> vector store -> retriever."""
from .chunking import Chunk, carregar_base, dividir_texto
from .embeddings import get_embedder
from .retriever import DocRecuperado, Retriever, get_retriever
from .vector_store import get_vector_store

__all__ = [
    "Chunk", "carregar_base", "dividir_texto",
    "get_embedder", "get_vector_store",
    "Retriever", "DocRecuperado", "get_retriever",
]
