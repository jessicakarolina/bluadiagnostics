"""Agentes do BluaDiagnostics.

Cada agente e uma funcao-no que recebe e devolve o BluaState compartilhado:
  - supervisor: roteamento por intencao + guardrails (ponto de entrada)
  - triagem:    coleta de sintomas com RAG + tools (pilar check-up)
  - prescricao: rascunho de prescricao para revisao medica (pilar prescricao)
  - escalada:   protocolo deterministico de emergencia (red flags)
"""
from .escalada import escalada
from .prescricao import prescricao
from .supervisor import rotear_apos_supervisor, supervisor
from .triagem import triagem

__all__ = ["supervisor", "triagem", "prescricao", "escalada", "rotear_apos_supervisor"]
