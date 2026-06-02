"""RAG — Etapa 1: Chunking.

Carrega os documentos markdown da base de conhecimento e os divide em chunks
de ~200-400 tokens com overlap, seguindo a recomendacao da secao 12.2 do
Challenge (chunks gigantes diluem relevancia e estouram contexto).

A contagem de tokens e aproximada por palavras (1 palavra ~ 1.3 tokens), o
que e suficiente para dimensionar chunks sem depender de um tokenizer externo.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..config import KNOWLEDGE_BASE_DIR, RAG


@dataclass
class Chunk:
    texto: str
    metadata: dict = field(default_factory=dict)


def _palavras_para_tokens(n_palavras: int) -> int:
    return int(n_palavras * 1.3)


def dividir_texto(texto: str, chunk_size: int, overlap: int, metadata: dict) -> list[Chunk]:
    """Divide um texto em chunks por janela deslizante de palavras.

    `chunk_size` e `overlap` sao expressos em tokens; convertidos para palavras.
    A divisao respeita paragrafos sempre que possivel para preservar contexto.
    """
    alvo_palavras = max(1, int(chunk_size / 1.3))
    overlap_palavras = max(0, int(overlap / 1.3))

    # Quebra por paragrafos e acumula ate atingir o tamanho alvo.
    paragrafos = [p.strip() for p in texto.split("\n\n") if p.strip()]
    chunks: list[Chunk] = []
    buffer: list[str] = []
    contagem = 0

    def _flush() -> None:
        nonlocal buffer, contagem
        if buffer:
            chunks.append(Chunk(texto="\n\n".join(buffer), metadata=dict(metadata)))

    for par in paragrafos:
        n = len(par.split())
        if contagem + n > alvo_palavras and buffer:
            _flush()
            # Mantem overlap: reaproveita o final do buffer anterior.
            palavras_anteriores = " ".join(buffer).split()
            cauda = palavras_anteriores[-overlap_palavras:] if overlap_palavras else []
            buffer = [" ".join(cauda)] if cauda else []
            contagem = len(cauda)
        buffer.append(par)
        contagem += n
    _flush()

    # Anota indice e contagem aproximada de tokens.
    for i, c in enumerate(chunks):
        c.metadata = {**c.metadata, "chunk_index": i, "tokens_aprox": _palavras_para_tokens(len(c.texto.split()))}
    return chunks


def carregar_base(diretorio: Path | None = None) -> list[Chunk]:
    """Carrega todos os .md da base de conhecimento e gera os chunks."""
    base = Path(diretorio or KNOWLEDGE_BASE_DIR)
    chunks: list[Chunk] = []
    for caminho in sorted(base.rglob("*.md")):
        texto = caminho.read_text(encoding="utf-8")
        categoria = caminho.parent.name
        meta = {"fonte": caminho.name, "categoria": categoria, "caminho": str(caminho.relative_to(base))}
        chunks.extend(dividir_texto(texto, RAG.chunk_size, RAG.chunk_overlap, meta))
    return chunks
