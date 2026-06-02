"""Orquestrador "lite" — mesma topologia do grafo, sem dependencia de LangGraph.

Por que existe: o ambiente de correcao/CI (e qualquer integrante sem chaves de
API ou sem o pacote langgraph instalado) precisa conseguir rodar o sistema de
ponta a ponta — inclusive os evals. Este modulo reimplementa o ciclo do grafo
em Python puro, reutilizando EXATAMENTE as mesmas funcoes-no e a mesma funcao de
roteamento condicional (`rotear_apos_supervisor`) usadas pelo grafo LangGraph
em builder.py. Assim garantimos paridade comportamental entre os dois caminhos.

Topologia (identica ao builder.py):

    supervisor --(condicional)--> triagem ---> supervisor   (aresta ciclica)
                              |--> prescricao -> FIM
                              |--> escalada ---> FIM
                              |--> fim --------> FIM

A trava `max_turnos_grafo` (config.GOV) impede loops infinitos no ciclo
triagem<->supervisor.
"""
from __future__ import annotations

from typing import Any

from ..config import GOV
from .nodes import escalada, prescricao, rotear_apos_supervisor, supervisor, triagem

_NOS = {"triagem": triagem, "prescricao": prescricao, "escalada": escalada}


def run_lite(state: dict[str, Any]) -> dict[str, Any]:
    """Executa o grafo em Python puro a partir de um BluaState inicial."""
    passos = 0
    limite = GOV.max_turnos_grafo * 2 + 4  # folga sobre o limite de turnos

    while passos < limite:
        passos += 1
        # Sempre passa pelo supervisor (ponto de entrada / re-roteamento).
        state = supervisor(state)
        rota = rotear_apos_supervisor(state)

        if rota == "fim" or rota == "END":
            break

        no = _NOS.get(rota)
        if no is None:
            state["proxima_acao"] = "fim"
            break

        state = no(state)

        # prescricao e escalada sao terminais (-> FIM).
        if rota in ("prescricao", "escalada"):
            break
        # triagem volta ao supervisor (ciclo); o supervisor encerra ao ver
        # que a resposta ja foi produzida e nao ha red flag.

    return state
