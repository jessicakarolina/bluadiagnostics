"""Agente de PRESCRICAO remota (pilar "prescricao inteligente").

Gera um RASCUNHO de sugestao terapeutica para revisao medica — nunca uma
prescricao final. Antes de sugerir, consulta o historico do paciente e valida
interacoes medicamentosas via tools. O principio HITL (Human-in-the-Loop) e
inegociavel: toda saida e marcada como rascunho e encaminhada para aprovacao
de um medico.

A saida passa por moderacao, que bloqueia qualquer linguagem que configure
prescricao autonoma (sem medico no loop).
"""
from __future__ import annotations

from ..guardrails import moderar_saida
from ..tools.schemas import schemas_para_api
from .base import rodar_com_tools
from .prompts_loader import system_prescricao


def prescricao(state):
    """No de prescricao: historico + interacoes -> rascunho revisavel."""
    state["agente_atual"] = "prescricao"

    resultado = rodar_com_tools(
        system=system_prescricao(),
        mensagens=state["mensagens"],
        tools=schemas_para_api(),
        paciente_id=state.get("paciente_id"),
    )

    mod = moderar_saida(resultado.texto)
    texto_final = mod.texto_seguro if not mod.aprovado else resultado.texto

    state["resposta"] = texto_final
    state["mensagens"] = list(state["mensagens"]) + [{"role": "assistant", "content": texto_final}]
    state["tool_calls"] = state.get("tool_calls", []) + resultado.tool_calls
    state["input_tokens"] = state.get("input_tokens", 0) + resultado.input_tokens
    state["output_tokens"] = state.get("output_tokens", 0) + resultado.output_tokens
    state["proxima_acao"] = "fim"
    return state
