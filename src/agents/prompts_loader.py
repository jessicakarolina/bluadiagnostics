"""Carregamento e composicao dos prompts (modularizados em /prompts).

Evita o antipattern de prompts hard-coded no codigo Python (secao 12.1):
cada arquivo .md e a fonte da verdade e e composto em runtime.
"""
from __future__ import annotations

from functools import lru_cache

from ..config import PROMPTS_DIR


@lru_cache(maxsize=None)
def carregar(nome: str) -> str:
    """Le um arquivo de prompt da pasta /prompts (com cache)."""
    caminho = PROMPTS_DIR / nome
    if not caminho.exists():
        return ""
    return caminho.read_text(encoding="utf-8")


def system_base(incluir_few_shot: bool = True) -> str:
    partes = [carregar("system_prompt.md")]
    if incluir_few_shot:
        fs = carregar("few_shot_examples.md")
        if fs:
            partes.append("\n\n# EXEMPLOS DE REFERENCIA\n" + fs)
    return "\n".join(partes)


def system_triagem(contexto_rag: str = "") -> str:
    partes = [system_base(), "\n\n", carregar("agent_triagem.md")]
    if contexto_rag:
        partes.append("\n\n# CONTEXTO_CLINICO (RAG)\n" + contexto_rag)
    return "".join(partes)


def system_prescricao() -> str:
    return system_base() + "\n\n" + carregar("agent_prescricao.md")
