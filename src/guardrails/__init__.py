"""Guardrails clinicos do BluaDiagnostics.

Reune as tres camadas de protecao em uma API unica:
  - deteccao de red flags (red_flags.py)
  - validacao de escopo + jailbreak + intencao (scope_validator.py)
  - moderacao de saida + anonimizacao LGPD (moderation.py)
"""
from .moderation import ModeracaoResult, anonimizar, moderar_saida
from .red_flags import RedFlagResult, detectar_red_flag
from .scope_validator import (
    EscopoResult,
    classificar_intencao,
    detectar_jailbreak,
    validar_escopo,
)

__all__ = [
    "RedFlagResult", "detectar_red_flag",
    "EscopoResult", "validar_escopo", "detectar_jailbreak", "classificar_intencao",
    "ModeracaoResult", "moderar_saida", "anonimizar",
]
