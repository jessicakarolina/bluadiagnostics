"""Montagem do grafo LangGraph do BluaDiagnostics.

Implementa a estrutura minima exigida pela Sprint 2 (secao 6.2):

    supervisor -> [ triagem | prescricao | escalada_humana ]

com tres caracteristicas que diferenciam um grafo "real" de um pipeline linear
(secao 12.2 e FAQ): (1) arestas CONDICIONAIS a partir do supervisor; (2) ESTADO
compartilhado (BluaState); (3) caminho CICLICO — triagem retorna ao supervisor
para decidir o proximo passo.

Este modulo so e usado quando o pacote `langgraph` esta instalado. Para o
caminho gratuito/offline (sem langgraph), use `run_lite` em graph/lite.py, que
reproduz a mesma topologia em Python puro. A funcao `build_graph` levanta
ImportError com mensagem clara se a dependencia faltar.
"""
from __future__ import annotations

from .nodes import escalada, prescricao, rotear_apos_supervisor, supervisor, triagem
from .state import BluaState


def build_graph():
    """Constroi e compila o grafo LangGraph.

    Retorna o grafo compilado (com .invoke). Requer `pip install langgraph`.
    """
    try:
        from langgraph.graph import END, StateGraph
    except ImportError as exc:  # pragma: no cover - depende do ambiente
        raise ImportError(
            "langgraph nao esta instalado. Instale com 'pip install langgraph' "
            "ou use o orquestrador offline graph.lite.run_lite (caminho gratuito)."
        ) from exc

    workflow = StateGraph(BluaState)

    # Nos (agentes especializados).
    workflow.add_node("supervisor", supervisor)
    workflow.add_node("triagem", triagem)
    workflow.add_node("prescricao", prescricao)
    workflow.add_node("escalada", escalada)

    # Ponto de entrada.
    workflow.set_entry_point("supervisor")

    # Arestas CONDICIONAIS: o supervisor decide o destino por intent/red flag.
    workflow.add_conditional_edges(
        "supervisor",
        rotear_apos_supervisor,
        {
            "triagem": "triagem",
            "prescricao": "prescricao",
            "escalada": "escalada",
            "fim": END,
        },
    )

    # Aresta CICLICA: triagem volta ao supervisor (loop ate decisao final).
    workflow.add_edge("triagem", "supervisor")
    # Terminais.
    workflow.add_edge("prescricao", END)
    workflow.add_edge("escalada", END)

    return workflow.compile()
