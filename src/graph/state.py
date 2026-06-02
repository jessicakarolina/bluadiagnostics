"""Estado compartilhado do grafo BluaDiagnostics.

E o "quadro-negro" que todos os nos (supervisor, triagem, prescricao,
escalada) leem e escrevem. Mantem historico, contexto clinico recuperado via
RAG, flags de seguranca e a proxima acao decidida pelo supervisor.

Definido como TypedDict para compatibilidade nativa com LangGraph, mas usado
como dicionario comum tambem pelo runtime "lite" (offline).
"""
from __future__ import annotations

from typing import Any, Literal, TypedDict

ProximaAcao = Literal["triagem", "prescricao", "escalada", "fim"]


class BluaState(TypedDict, total=False):
    # Conversa
    mensagens: list[dict[str, Any]]      # historico [{role, content}]
    paciente_id: str | None

    # Sinais clinicos coletados na triagem
    sintomas_coletados: list[str]

    # Contexto recuperado via RAG (trechos da base de conhecimento)
    contexto_rag: list[dict[str, Any]]

    # Guardrails / roteamento
    intent: str | None
    red_flag: bool
    tipo_red_flag: str | None
    escalada: bool
    proxima_acao: ProximaAcao

    # Saida e telemetria
    resposta: str
    tool_calls: list[dict[str, Any]]     # log das tools acionadas
    agente_atual: str
    turnos: int
    input_tokens: int
    output_tokens: int


def estado_inicial(mensagem_usuario: str, paciente_id: str | None = "BEN-001-TESTE") -> BluaState:
    """Cria um estado novo a partir da primeira mensagem do usuario."""
    return BluaState(
        mensagens=[{"role": "user", "content": mensagem_usuario}],
        paciente_id=paciente_id,
        sintomas_coletados=[],
        contexto_rag=[],
        intent=None,
        red_flag=False,
        tipo_red_flag=None,
        escalada=False,
        proxima_acao="triagem",
        resposta="",
        tool_calls=[],
        agente_atual="supervisor",
        turnos=0,
        input_tokens=0,
        output_tokens=0,
    )
