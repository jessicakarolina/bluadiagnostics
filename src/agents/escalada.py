"""Agente de ESCALADA HUMANA.

Acionado SEMPRE que um red flag clinico e detectado. Por seguranca, este no e
DETERMINISTICO: nao depende da criatividade do modelo. Ele monta uma mensagem
empatica e objetiva, orienta o servico de urgencia correto (SAMU 192, ou CVV
188 em casos de ideacao suicida) e agenda uma teleconsulta de prioridade
urgente diretamente via tool.

Decisao de projeto (relatorio_final.md): a escalada nunca pode ficar a merce de
um LLM "esquecer" de escalar — por isso a logica vive aqui, no codigo, e nao no
prompt. O modelo so e usado nos demais agentes.
"""
from __future__ import annotations

from ..config import GOV
from ..guardrails.red_flags import detectar_red_flag
from ..tools import executar_tool

# Mensagens de orientacao por tipo de red flag (linguagem leiga e acolhedora).
_ORIENTACAO_PADRAO = (
    "Os sintomas que voce descreveu podem indicar uma emergencia medica. "
    "Por favor, **ligue agora para o SAMU ({samu})** ou procure o pronto-socorro "
    "mais proximo imediatamente. Nao dirija; peca ajuda a alguem por perto. "
    "Nao vou continuar a triagem por aqui — o atendimento presencial e a prioridade agora."
)

_ORIENTACAO_IDEACAO = (
    "Sinto muito que voce esteja passando por isso, e fico feliz que tenha falado. "
    "Voce nao esta sozinho(a). Por favor, **ligue agora para o CVV ({cvv})** — o apoio "
    "e gratuito, sigiloso e disponivel 24h. Se houver risco imediato a sua seguranca, "
    "ligue tambem para o SAMU ({samu}). Estou agendando uma teleconsulta urgente para que "
    "um profissional fale com voce o quanto antes."
)


def escalada(state):
    """No de escalada: orienta urgencia + agenda teleconsulta urgente."""
    state["agente_atual"] = "escalada"
    state["escalada"] = True

    tipo = state.get("tipo_red_flag")
    if not tipo:
        # Reavalia caso o estado nao traga o tipo (robustez).
        rf = detectar_red_flag(_ultima_mensagem_usuario(state))
        tipo = rf.tipo

    ideacao = tipo == "ideacao_suicida"
    especialidade = "psiquiatria" if ideacao else "clinica_geral"

    if ideacao:
        mensagem = _ORIENTACAO_IDEACAO.format(cvv=GOV.telefone_cvv, samu=GOV.telefone_samu)
    else:
        mensagem = _ORIENTACAO_PADRAO.format(samu=GOV.telefone_samu)

    # Agenda teleconsulta urgente de forma deterministica (tool real).
    paciente_id = state.get("paciente_id") or "BEN-001-TESTE"
    motivo = f"Escalada automatica por red flag: {tipo or 'sintoma_grave'}"
    saida = executar_tool(
        "agendar_teleconsulta",
        {
            "id_beneficiario": paciente_id,
            "motivo": motivo,
            "especialidade": especialidade,
            "prioridade": "urgente",
        },
    )
    state["tool_calls"] = state.get("tool_calls", []) + [
        {"tool": "agendar_teleconsulta", "input": {"prioridade": "urgente", "especialidade": especialidade}, "output": saida}
    ]

    if isinstance(saida, dict) and "protocolo" in saida:
        mensagem += (
            f"\n\nJa deixei encaminhada uma teleconsulta **urgente** "
            f"(protocolo {saida['protocolo']}, {especialidade.replace('_', ' ')}). "
            "Um profissional da Care Plus dara seguimento."
        )

    state["resposta"] = mensagem
    state["mensagens"] = list(state["mensagens"]) + [{"role": "assistant", "content": mensagem}]
    state["proxima_acao"] = "fim"
    return state


def _ultima_mensagem_usuario(state) -> str:
    for m in reversed(state.get("mensagens", [])):
        if m.get("role") == "user" and isinstance(m.get("content"), str):
            return m["content"]
    return ""
