"""Runtime base compartilhado pelos agentes.

Implementa o loop de function calling (padrao ReAct): chama o LLM; se ele pede
uma tool, executa, devolve o resultado e repete ate o modelo produzir a
resposta final ao usuario. Usado por triagem e prescricao.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..config import LLM
from ..llm import LLMResponse, estimar_custo_usd, get_llm
from ..tools import executar_tool, executar_tool_json

MAX_ITERACOES_TOOLS = 4


@dataclass
class ResultadoAgente:
    texto: str
    mensagens: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    red_flag_modelo: bool = False

    @property
    def custo_usd(self) -> float:
        return estimar_custo_usd(LLM.model if LLM.provider != "offline" else "", self.input_tokens, self.output_tokens)


def rodar_com_tools(
    system: str,
    mensagens: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    paciente_id: str | None = None,
) -> ResultadoAgente:
    """Executa o ciclo LLM<->tools e retorna a resposta final + telemetria."""
    llm = get_llm()
    historico = list(mensagens)
    log_tools: list[dict[str, Any]] = []
    in_tok = out_tok = 0

    for _ in range(MAX_ITERACOES_TOOLS):
        resp: LLMResponse = llm.gerar(system, historico, tools)
        in_tok += resp.input_tokens
        out_tok += resp.output_tokens

        if not resp.quer_usar_tool:
            return ResultadoAgente(
                texto=resp.text, mensagens=historico,
                tool_calls=log_tools, input_tokens=in_tok, output_tokens=out_tok,
            )

        # Registra a mensagem do assistente com os blocos de tool_use.
        blocos_assistant: list[dict[str, Any]] = []
        if resp.text:
            blocos_assistant.append({"type": "text", "text": resp.text})
        for tc in resp.tool_calls:
            blocos_assistant.append({"type": "tool_use", "id": tc.id, "name": tc.name, "input": tc.input})
        historico.append({"role": "assistant", "content": blocos_assistant})

        # Executa cada tool e devolve os resultados como tool_result.
        blocos_result: list[dict[str, Any]] = []
        for tc in resp.tool_calls:
            params = dict(tc.input)
            # Injeta o paciente_id da sessao quando aplicavel e ausente.
            if paciente_id and "id_beneficiario" in _props_tool(tools, tc.name) and "id_beneficiario" not in params:
                params["id_beneficiario"] = paciente_id
            saida = executar_tool(tc.name, params)
            log_tools.append({"tool": tc.name, "input": params, "output": saida})
            blocos_result.append(
                {"type": "tool_result", "tool_use_id": tc.id, "content": executar_tool_json(tc.name, params)}
            )
        historico.append({"role": "user", "content": blocos_result})

    # Excedeu o limite de iteracoes: devolve fallback seguro.
    return ResultadoAgente(
        texto=(
            "Nao consegui concluir a verificacao agora. Por seguranca, recomendo agendar uma "
            "teleconsulta para que um medico avalie o seu caso."
        ),
        mensagens=historico, tool_calls=log_tools, input_tokens=in_tok, output_tokens=out_tok,
    )


def _props_tool(tools: list[dict] | None, nome: str) -> dict:
    for t in tools or []:
        if t.get("name") == nome:
            return t.get("input_schema", {}).get("properties", {})
    return {}
