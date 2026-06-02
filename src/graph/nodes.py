"""Nos do grafo BluaDiagnostics.

Camada fina que expoe as funcoes dos agentes como nos do grafo. Manter este
modulo separado deixa explicita a fronteira entre "logica de agente" (em
src/agents) e "topologia do grafo" (em src/graph), conforme a arvore da
secao 6.3 do Challenge.
"""
from __future__ import annotations

from ..agents import escalada, prescricao, rotear_apos_supervisor, supervisor, triagem

__all__ = ["supervisor", "triagem", "prescricao", "escalada", "rotear_apos_supervisor"]
