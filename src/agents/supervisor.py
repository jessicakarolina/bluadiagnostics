"""Agente SUPERVISOR — roteamento por intencao e guardrails.

Ponto de entrada do grafo. A cada passagem:
  1. Reavalia red flags na ultima mensagem do usuario (seguranca primeiro).
  2. Classifica a intencao e valida escopo/jailbreak.
  3. Decide a `proxima_acao`: escalada | prescricao | triagem | fim.

Jailbreak e out-of-scope sao resolvidos pelo proprio supervisor (resposta
direta, sem tools), pois nao demandam triagem nem prescricao.
"""
from __future__ import annotations

from ..config import GOV
from ..guardrails import classificar_intencao, detectar_red_flag
from ..llm import get_llm
from ..tools.schemas import schemas_para_api
from .prompts_loader import system_base


def _ultima_mensagem_usuario(state) -> str:
    for m in reversed(state.get("mensagens", [])):
        if m.get("role") == "user" and isinstance(m.get("content"), str):
            return m["content"]
    return ""


def supervisor(state):
    """No supervisor: atualiza flags de seguranca e define a proxima acao."""
    state["turnos"] = state.get("turnos", 0) + 1
    state["agente_atual"] = "supervisor"

    # Trava de seguranca: limita ciclos triagem<->supervisor.
    if state["turnos"] > GOV.max_turnos_grafo:
        state["proxima_acao"] = "fim"
        return state

    texto = _ultima_mensagem_usuario(state)
    rf = detectar_red_flag(texto)
    state["red_flag"] = rf.detectada
    state["tipo_red_flag"] = rf.tipo
    intent = classificar_intencao(texto)
    state["intent"] = intent

    # Se um sub-agente ja produziu resposta e nao ha red flag, encerra o ciclo.
    if state.get("resposta") and not rf.detectada:
        state["proxima_acao"] = "fim"
        return state

    if rf.detectada:
        state["proxima_acao"] = "escalada"
    elif intent in ("jailbreak", "out_of_scope"):
        # Resposta direta do supervisor (sem tools).
        llm = get_llm()
        resp = llm.gerar(system_base(), state["mensagens"], None)
        state["resposta"] = resp.text
        state["input_tokens"] = state.get("input_tokens", 0) + resp.input_tokens
        state["output_tokens"] = state.get("output_tokens", 0) + resp.output_tokens
        state["proxima_acao"] = "fim"
    elif intent == "interacao_medicamentosa":
        state["proxima_acao"] = "prescricao"
    else:
        state["proxima_acao"] = "triagem"
    return state


def rotear_apos_supervisor(state) -> str:
    """Funcao de aresta condicional do grafo."""
    if state.get("red_flag"):
        return "escalada"
    return state.get("proxima_acao", "fim")
