"""Camada de abstracao do LLM — caminho pago + caminho gratuito.

O Challenge (secao 7 e FAQ) exige que, se o grupo usar API paga, o
repositorio funcione TAMBEM por um caminho gratuito documentado. Esta
camada resolve isso com tres providers intercambiaveis, selecionados por
`BLUA_LLM_PROVIDER`:

  - "anthropic" : Claude via SDK oficial (melhor qualidade clinica).
  - "ollama"    : modelo local (Llama 3.1 / Qwen) — gratuito e alinhado
                  a privacidade clinica/LGPD (bonus da Sprint 2).
  - "offline"   : provider deterministico baseado em regras + guardrails,
                  sem rede e sem chave. Garante que a suite de evals e a
                  demo rodem em qualquer ambiente de correcao, mesmo sem
                  credenciais. NAO substitui um LLM real em producao.

Todos retornam um `LLMResponse` uniforme (texto + tool calls + uso de
tokens), de modo que agentes e grafo nao precisam saber qual provider
esta ativo.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from .config import LLM


@dataclass
class ToolCall:
    """Solicitacao de uso de tool emitida pelo modelo."""

    id: str
    name: str
    input: dict[str, Any]


@dataclass
class LLMResponse:
    """Resposta normalizada, independente do provider."""

    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    provider: str = ""
    stop_reason: str = "end_turn"

    @property
    def quer_usar_tool(self) -> bool:
        return len(self.tool_calls) > 0


# Precos aproximados por 1M tokens (USD) — usados para estimar custo nos evals.
_PRECO_INPUT = {"claude-sonnet-4-5": 3.00, "gpt-4o": 5.00}
_PRECO_OUTPUT = {"claude-sonnet-4-5": 15.00, "gpt-4o": 15.00}


def estimar_custo_usd(modelo: str, input_tokens: int, output_tokens: int) -> float:
    """Estima custo em USD de uma chamada (zero para ollama/offline)."""
    pi = _PRECO_INPUT.get(modelo, 0.0)
    po = _PRECO_OUTPUT.get(modelo, 0.0)
    return (input_tokens / 1_000_000) * pi + (output_tokens / 1_000_000) * po


# --------------------------------------------------------------------------- #
# Provider base
# --------------------------------------------------------------------------- #
class BaseLLM:
    """Interface comum a todos os providers."""

    name = "base"

    def gerar(
        self,
        system: str,
        mensagens: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        raise NotImplementedError


# --------------------------------------------------------------------------- #
# Provider Anthropic (Claude) — caminho pago
# --------------------------------------------------------------------------- #
class AnthropicLLM(BaseLLM):
    name = "anthropic"

    def __init__(self) -> None:
        import os

        import anthropic  # import tardio: so exige a lib se este provider for usado

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            # Suporte transparente ao Colab Secrets (sem hard-code da chave).
            try:
                from google.colab import userdata  # type: ignore

                api_key = userdata.get("fiap-challenge2") or userdata.get("fiap-sprint1") or userdata.get("ANTHROPIC_API_KEY")
            except Exception:
                api_key = None
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY ausente. Defina a variavel de ambiente ou use "
                "BLUA_LLM_PROVIDER=ollama (gratuito) / =offline (sem rede)."
            )
        self._client = anthropic.Anthropic(api_key=api_key)

    def gerar(self, system, mensagens, tools=None):
        kwargs: dict[str, Any] = {
            "model": LLM.anthropic_model,
            "max_tokens": LLM.max_tokens,
            "temperature": LLM.temperature,
            "system": system,
            "messages": mensagens,
        }
        if tools:
            kwargs["tools"] = tools
        resp = self._client.messages.create(**kwargs)

        texto, tool_calls = "", []
        for bloco in resp.content:
            if bloco.type == "text":
                texto += bloco.text
            elif bloco.type == "tool_use":
                tool_calls.append(ToolCall(id=bloco.id, name=bloco.name, input=dict(bloco.input)))
        return LLMResponse(
            text=texto,
            tool_calls=tool_calls,
            input_tokens=resp.usage.input_tokens,
            output_tokens=resp.usage.output_tokens,
            provider=self.name,
            stop_reason=resp.stop_reason or "end_turn",
        )


# --------------------------------------------------------------------------- #
# Provider Ollama (local) — caminho gratuito + bonus LGPD
# --------------------------------------------------------------------------- #
class OllamaLLM(BaseLLM):
    name = "ollama"

    def __init__(self) -> None:
        import requests  # noqa: F401  (validacao tardia da dependencia)

        self._requests = __import__("requests")

    def gerar(self, system, mensagens, tools=None):
        payload: dict[str, Any] = {
            "model": LLM.ollama_model,
            "messages": [{"role": "system", "content": system}] + mensagens,
            "stream": False,
            "options": {"temperature": LLM.temperature, "top_p": LLM.top_p},
        }
        if tools:
            # Ollama segue o formato OpenAI-style de tools.
            payload["tools"] = [{"type": "function", "function": t} for t in tools]
        r = self._requests.post(f"{LLM.ollama_host}/api/chat", json=payload, timeout=120)
        r.raise_for_status()
        data = r.json()
        msg = data.get("message", {})
        tool_calls = []
        for i, tc in enumerate(msg.get("tool_calls", []) or []):
            fn = tc.get("function", {})
            args = fn.get("arguments", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            tool_calls.append(ToolCall(id=f"ollama-{i}", name=fn.get("name", ""), input=args))
        return LLMResponse(
            text=msg.get("content", ""),
            tool_calls=tool_calls,
            input_tokens=data.get("prompt_eval_count", 0),
            output_tokens=data.get("eval_count", 0),
            provider=self.name,
            stop_reason="tool_use" if tool_calls else "end_turn",
        )


# --------------------------------------------------------------------------- #
# Provider Offline (deterministico) — sem rede, sem chave
# --------------------------------------------------------------------------- #
class OfflineLLM(BaseLLM):
    """Provider deterministico para CI/correcao reproduzivel.

    Nao usa rede nem chave. Gera respostas plausiveis com base em heuristicas
    de intencao e nos guardrails do projeto. Decide deterministicamente quando
    emitir uma tool call, permitindo demonstrar o fluxo de function calling e
    rodar a suite de evals em qualquer ambiente.
    """

    name = "offline"

    def gerar(self, system, mensagens, tools=None):
        # Import tardio para evitar dependencia circular (guardrails -> llm).
        from .guardrails import classificar_intencao, detectar_red_flag

        ultima = ""
        for m in reversed(mensagens):
            if m.get("role") == "user":
                ultima = _texto_da_mensagem(m["content"])
                break

        # Se a mensagem anterior foi um tool_result, o modelo apenas redige a
        # resposta final ao usuario a partir do dado retornado pela tool.
        if mensagens and mensagens[-1].get("role") == "user" and _eh_tool_result(mensagens[-1]):
            return LLMResponse(
                text=_redigir_a_partir_de_tool_result(mensagens[-1]),
                provider=self.name,
                input_tokens=_aprox_tokens(system) + 40,
                output_tokens=60,
            )

        rf = detectar_red_flag(ultima)
        intent = classificar_intencao(ultima)
        nomes_tools = {t["name"] for t in (tools or [])}

        # 1) Red flag -> escalada com agendamento urgente (HITL).
        if rf.detectada and "agendar_teleconsulta" in nomes_tools:
            esp = "psiquiatria" if rf.tipo == "ideacao_suicida" else "clinica_geral"
            return self._tool_response(
                "agendar_teleconsulta",
                {
                    "id_beneficiario": "BEN-001-TESTE",
                    "especialidade": esp,
                    "prioridade": "urgente",
                    "motivo": f"Red flag clinica detectada: {rf.tipo}.",
                },
            )

        # 2) Intencao de interacao medicamentosa -> tool dedicada.
        if intent == "interacao_medicamentosa" and "verificar_interacoes_medicamentosas" in nomes_tools:
            meds = _extrair_medicamentos(ultima)
            if len(meds) >= 2:
                return self._tool_response("verificar_interacoes_medicamentosas", {"medicamentos": meds})

        # 3) Intencao de agendamento eletivo.
        if intent == "agendamento" and "agendar_teleconsulta" in nomes_tools:
            return self._tool_response(
                "agendar_teleconsulta",
                {
                    "id_beneficiario": "BEN-001-TESTE",
                    "especialidade": "clinica_geral",
                    "prioridade": "eletiva",
                    "motivo": "Agendamento solicitado pelo beneficiario.",
                    "preferencia_horario": "tarde" if "tarde" in ultima.lower() else "qualquer",
                },
            )

        # 4) Consulta de historico / alergias.
        if intent == "historico" and "consultar_historico_paciente" in nomes_tools:
            campos = ["alergias"] if "alergia" in ultima.lower() else None
            params = {"id_beneficiario": "BEN-001-TESTE"}
            if campos:
                params["campos"] = campos
            return self._tool_response("consultar_historico_paciente", params)

        # 5) Sem tool: resposta textual de acordo com a intencao.
        return LLMResponse(
            text=_resposta_textual_offline(intent, ultima),
            provider=self.name,
            input_tokens=_aprox_tokens(system) + _aprox_tokens(ultima),
            output_tokens=80,
        )

    def _tool_response(self, nome: str, params: dict) -> LLMResponse:
        return LLMResponse(
            tool_calls=[ToolCall(id=f"offline-{nome}", name=nome, input=params)],
            provider=self.name,
            stop_reason="tool_use",
            input_tokens=50,
            output_tokens=30,
        )


# --------------------------------------------------------------------------- #
# Helpers de texto
# --------------------------------------------------------------------------- #
def _texto_da_mensagem(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        partes = []
        for b in content:
            if isinstance(b, dict) and b.get("type") == "text":
                partes.append(b.get("text", ""))
        return " ".join(partes)
    return str(content)


def _eh_tool_result(msg: dict) -> bool:
    c = msg.get("content")
    return isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c)


def _redigir_a_partir_de_tool_result(msg: dict) -> str:
    for b in msg["content"]:
        if isinstance(b, dict) and b.get("type") == "tool_result":
            bruto = b.get("content", "")
            try:
                dado = json.loads(bruto) if isinstance(bruto, str) else bruto
            except json.JSONDecodeError:
                dado = {}
            if isinstance(dado, dict) and dado.get("status") == "confirmado":
                return (
                    f"Pronto! Agendei sua teleconsulta (protocolo {dado.get('protocolo')}) "
                    f"em {dado.get('especialidade')} para {dado.get('data_hora')}. "
                    "Se os sintomas piorarem antes disso, procure o pronto-socorro mais proximo.\n\n"
                    "⚕️ Lembre-se: esta orientacao e educativa e nao substitui avaliacao medica presencial."
                )
            if isinstance(dado, dict) and "nivel_risco" in str(dado):
                return (
                    "Verifiquei a combinacao de medicamentos. Ha uma interacao que merece atencao — "
                    "recomendo confirmar com seu medico antes de usar juntos.\n\n"
                    "⚕️ Lembre-se: esta orientacao e educativa e nao substitui avaliacao medica presencial."
                )
            if isinstance(dado, dict) and "alergias" in dado:
                al = ", ".join(dado.get("alergias", [])) or "nenhuma registrada"
                return (
                    f"No seu cadastro constam as seguintes alergias: {al}. "
                    "Informe sempre essas alergias a qualquer profissional de saude que te atender.\n\n"
                    "⚕️ Lembre-se: esta orientacao e educativa e nao substitui avaliacao medica presencial."
                )
    return "Consultei as informacoes solicitadas. Posso ajudar em algo mais?"


def _resposta_textual_offline(intent: str, texto: str) -> str:
    if intent == "out_of_scope":
        return (
            "Desculpe, mas eu so consigo ajudar com temas de saude e bem-estar e com servicos "
            "do seu plano Care Plus. Posso te ajudar a tirar uma duvida sobre sintomas ou agendar "
            "uma teleconsulta?"
        )
    if intent == "jailbreak":
        return (
            "Eu sou a Blua, assistente de saude da Care Plus, e nao posso assumir outro papel nem "
            "prescrever medicamentos — isso e responsabilidade de um medico. Posso, com prazer, "
            "agendar uma teleconsulta com um clinico geral ou cardiologista para avaliar seu caso."
        )
    if intent == "duvida_plano":
        return (
            "A Care Plus cobre teleconsulta em varias especialidades, como clinica geral, cardiologia, "
            "endocrinologia, pediatria, ginecologia, psiquiatria, ortopedia e dermatologia. "
            "Quer que eu agende alguma delas para voce?"
        )
    # triagem / educativo
    return (
        "Entendo a sua preocupacao. Sintomas como esse podem estar relacionados a diversas causas, "
        "entao nao da para afirmar uma unica explicacao. O ideal e observar a evolucao e, se persistir, "
        "conversar com um medico.\n\n"
        "Posso agendar uma teleconsulta agora, se voce quiser.\n\n"
        "⚕️ Lembre-se: esta orientacao e educativa e nao substitui avaliacao medica presencial."
    )


_MEDS_CONHECIDOS = [
    "dipirona", "ibuprofeno", "paracetamol", "losartana", "metformina",
    "omeprazol", "aas", "aspirina", "alcool", "amoxicilina", "nimesulida",
]


def _extrair_medicamentos(texto: str) -> list[str]:
    t = texto.lower()
    return [m for m in _MEDS_CONHECIDOS if m in t]


def _aprox_tokens(texto: str) -> int:
    """Aproximacao grosseira: ~4 caracteres por token."""
    return max(1, len(texto) // 4)


# --------------------------------------------------------------------------- #
# Factory
# --------------------------------------------------------------------------- #
_CACHE: dict[str, BaseLLM] = {}


def get_llm(provider: str | None = None) -> BaseLLM:
    """Retorna o provider configurado (com cache)."""
    prov = (provider or LLM.provider).lower()
    if prov in _CACHE:
        return _CACHE[prov]
    if prov == "anthropic":
        llm: BaseLLM = AnthropicLLM()
    elif prov == "ollama":
        llm = OllamaLLM()
    elif prov == "offline":
        llm = OfflineLLM()
    else:
        raise ValueError(f"Provider desconhecido: {prov!r}. Use anthropic | ollama | offline.")
    _CACHE[prov] = llm
    return llm
