"""Agente de TRIAGEM clinica.

Responsavel pela coleta estruturada de sintomas e pela triagem inicial
(pilar "check-up digital"). Antes de chamar o LLM, recupera contexto clinico
relevante via RAG (protocolos, cartilhas, bulas) e o injeta no system prompt.
Pode acionar tools (historico, wearables, protocolos, agendamento) no padrao
ReAct. A saida passa por moderacao antes de ser devolvida ao usuario.

No grafo, este no devolve o controle ao supervisor (aresta ciclica), que
decide se encerra ou segue. A `proxima_acao` e marcada como "fim" porque, na
versao atual, uma rodada de triagem ja produz a resposta ao beneficiario.
"""
from __future__ import annotations

from ..guardrails import moderar_saida
from ..rag import get_retriever
from ..tools.schemas import schemas_para_api
from .base import rodar_com_tools
from .prompts_loader import system_triagem


def _ultima_mensagem_usuario(state) -> str:
    for m in reversed(state.get("mensagens", [])):
        if m.get("role") == "user" and isinstance(m.get("content"), str):
            return m["content"]
    return ""


def _formatar_contexto_rag(docs) -> str:
    """Monta o bloco textual de contexto a partir dos trechos recuperados."""
    linhas = []
    for i, d in enumerate(docs, 1):
        fonte = d.get("fonte", "base_clinica")
        trecho = d.get("texto", "").strip()
        linhas.append(f"[{i}] (fonte: {fonte})\n{trecho}")
    return "\n\n".join(linhas)


def triagem(state):
    """No de triagem: RAG -> LLM(+tools) -> moderacao -> estado."""
    state["agente_atual"] = "triagem"
    consulta = _ultima_mensagem_usuario(state)

    # 1. Recupera contexto clinico via RAG e registra no estado.
    docs: list[dict] = []
    try:
        retriever = get_retriever()
        for r in retriever.buscar(consulta):
            docs.append({"texto": r.texto, "fonte": r.fonte, "score": round(r.score, 4)})
    except Exception:
        docs = []
    state["contexto_rag"] = docs
    contexto_txt = _formatar_contexto_rag(docs)

    # 2. Chama o LLM com tools disponiveis (padrao ReAct).
    system = system_triagem(contexto_txt)
    resultado = rodar_com_tools(
        system=system,
        mensagens=state["mensagens"],
        tools=schemas_para_api(),
        paciente_id=state.get("paciente_id"),
    )

    # 3. Modera a saida (bloqueia diagnostico definitivo / prescricao indevida).
    mod = moderar_saida(resultado.texto)
    texto_final = mod.texto_seguro if not mod.aprovado else resultado.texto

    # 4. Atualiza estado e telemetria.
    state["resposta"] = texto_final
    state["mensagens"] = list(state["mensagens"]) + [{"role": "assistant", "content": texto_final}]
    state["tool_calls"] = state.get("tool_calls", []) + resultado.tool_calls
    state["input_tokens"] = state.get("input_tokens", 0) + resultado.input_tokens
    state["output_tokens"] = state.get("output_tokens", 0) + resultado.output_tokens
    state["proxima_acao"] = "fim"
    return state
