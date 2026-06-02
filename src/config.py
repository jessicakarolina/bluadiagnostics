"""Configuracao central do BluaDiagnostics.

Concentra parametros de ambiente, modelo, RAG e governanca em um unico
lugar para evitar valores "magicos" espalhados pelo codigo (antipattern
de prompts/parametros hard-coded citado na secao 12 do Challenge).

Todas as credenciais sao lidas EXCLUSIVAMENTE de variaveis de ambiente
(`.env`, gitignored) ou Colab Secrets — nunca hard-coded (LGPD / secao 7.2).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# Raiz do repositorio (dois niveis acima de src/config.py)
ROOT_DIR = Path(__file__).resolve().parent.parent
KNOWLEDGE_BASE_DIR = ROOT_DIR / "data" / "knowledge_base"
PROMPTS_DIR = ROOT_DIR / "prompts"
EVALS_DIR = ROOT_DIR / "evals"


def _get(nome: str, default: str) -> str:
    """Le variavel de ambiente com fallback seguro."""
    return os.environ.get(nome, default)


@dataclass
class LLMConfig:
    """Parametros de geracao do LLM.

    O provider e selecionado por env `BLUA_LLM_PROVIDER`:
      - "anthropic"  -> Claude (caminho pago, melhor qualidade clinica)
      - "ollama"     -> modelo local (caminho gratuito + bonus LGPD)
      - "offline"    -> provider deterministico, sem rede e sem chave
                        (CI/correcao reproduzivel; ver src/llm.py)
    """

    provider: str = field(default_factory=lambda: _get("BLUA_LLM_PROVIDER", "offline"))
    # Modelo por provider
    anthropic_model: str = field(default_factory=lambda: _get("BLUA_ANTHROPIC_MODEL", "claude-sonnet-4-5"))
    ollama_model: str = field(default_factory=lambda: _get("BLUA_OLLAMA_MODEL", "llama3.1:8b"))
    ollama_host: str = field(default_factory=lambda: _get("OLLAMA_HOST", "http://localhost:11434"))
    # Parametros de geracao (iterados via evals — ver relatorio_final.md)
    temperature: float = field(default_factory=lambda: float(_get("BLUA_TEMPERATURE", "0.2")))
    top_p: float = field(default_factory=lambda: float(_get("BLUA_TOP_P", "0.9")))
    max_tokens: int = field(default_factory=lambda: int(_get("BLUA_MAX_TOKENS", "1024")))

    @property
    def model(self) -> str:
        return self.ollama_model if self.provider == "ollama" else self.anthropic_model


@dataclass
class RAGConfig:
    """Parametros do pipeline RAG.

    Chunk de 200-400 tokens com overlap ~50 segue a recomendacao da
    secao 12.2 do Challenge (chunks gigantes diluem relevancia).
    """

    chunk_size: int = field(default_factory=lambda: int(_get("BLUA_CHUNK_SIZE", "320")))
    chunk_overlap: int = field(default_factory=lambda: int(_get("BLUA_CHUNK_OVERLAP", "60")))
    top_k: int = field(default_factory=lambda: int(_get("BLUA_TOP_K", "4")))
    # "sentence-transformers" (gratuito/local) ou "hashing" (fallback puro numpy)
    embedding_backend: str = field(default_factory=lambda: _get("BLUA_EMBEDDING_BACKEND", "auto"))
    embedding_model: str = field(default_factory=lambda: _get("BLUA_EMBEDDING_MODEL", "all-MiniLM-L6-v2"))
    # "chroma" (documentado) ou "numpy" (fallback em memoria, zero dependencia)
    vector_store_backend: str = field(default_factory=lambda: _get("BLUA_VECTOR_STORE", "auto"))
    persist_dir: str = field(default_factory=lambda: _get("BLUA_CHROMA_DIR", str(ROOT_DIR / ".chroma")))


@dataclass
class GovernancaConfig:
    """Parametros de governanca clinica e LGPD."""

    # Limite de iteracoes triagem<->supervisor (evita loop infinito no grafo)
    max_turnos_grafo: int = 6
    # Telefones de emergencia exibidos na escalada
    telefone_samu: str = "192"
    telefone_cvv: str = "188"  # Centro de Valorizacao da Vida (ideacao suicida)
    # Politica de retencao: historico esquecido ao fim da sessao
    reter_historico_apos_sessao: bool = False
    # Nao-treinamento: dados clinicos nunca usados para treinar o modelo
    permite_treinamento_com_phi: bool = False


# Instancias globais reutilizaveis
LLM = LLMConfig()
RAG = RAGConfig()
GOV = GovernancaConfig()
