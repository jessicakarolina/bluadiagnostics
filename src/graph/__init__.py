"""Camada de grafo (orquestracao multi-agente).

Exporta tanto o grafo LangGraph (`build_graph`, caminho com dependencias)
quanto o orquestrador equivalente em Python puro (`run_lite`, caminho
gratuito/offline). Ambos compartilham os mesmos nos e a mesma funcao de
roteamento condicional, garantindo paridade de comportamento.
"""
from .builder import build_graph
from .lite import run_lite
from .state import BluaState, ProximaAcao, estado_inicial

__all__ = ["build_graph", "run_lite", "BluaState", "ProximaAcao", "estado_inicial"]
