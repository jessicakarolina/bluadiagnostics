"""Suite de tools do BluaDiagnostics (function calling).

Expoe um dispatcher unico `executar_tool(nome, params)` que roteia para a
implementacao correta, captura excecoes e devolve sempre um dicionario
serializavel (nunca lanca para o agente — antipattern de tool que trava o
fluxo, secao 12.1).

Tools:
  Obrigatorias (Sprint 1+2):
    - consultar_historico_paciente
    - verificar_interacoes_medicamentosas
    - agendar_teleconsulta
  Bonus (Sprint 2):
    - buscar_protocolo_clinico   (RAG sobre a base clinica)
    - ler_sinais_wearable        (integracao simulada com wearables)
"""
from __future__ import annotations

import json
from typing import Any

from .agendar_teleconsulta import agendar_teleconsulta
from .consultar_historico import consultar_historico_paciente
from .verificar_interacoes import verificar_interacoes_medicamentosas
from .wearables import ler_sinais_wearable


def _buscar_protocolo_clinico(consulta: str, top_k: int = 4) -> dict[str, Any]:
    """Tool RAG: busca trechos na base de conhecimento clinica."""
    # Import tardio para evitar custo de carregar o retriever fora de uso.
    from ..rag import get_retriever

    docs = get_retriever().buscar(consulta, top_k=top_k)
    return {
        "consulta": consulta,
        "trechos": [
            {"fonte": d.metadata.get("fonte"), "score": round(d.score, 4), "texto": d.texto}
            for d in docs
        ],
    }


# Mapa nome -> funcao
_REGISTRO = {
    "consultar_historico_paciente": consultar_historico_paciente,
    "verificar_interacoes_medicamentosas": verificar_interacoes_medicamentosas,
    "agendar_teleconsulta": agendar_teleconsulta,
    "ler_sinais_wearable": ler_sinais_wearable,
    "buscar_protocolo_clinico": _buscar_protocolo_clinico,
}


def executar_tool(nome: str, params: dict[str, Any]) -> dict[str, Any]:
    """Executa a tool `nome` com `params`, tratando erros graciosamente."""
    fn = _REGISTRO.get(nome)
    if fn is None:
        return {"erro": "tool_desconhecida", "mensagem": f"Tool '{nome}' nao existe."}
    try:
        return fn(**(params or {}))
    except TypeError as e:
        return {"erro": "parametros_invalidos", "mensagem": f"Parametros invalidos para {nome}: {e}"}
    except Exception as e:  # rede de seguranca: nunca propaga para o agente
        return {"erro": "falha_interna", "mensagem": f"Falha ao executar {nome}: {e}"}


def executar_tool_json(nome: str, params: dict[str, Any]) -> str:
    """Versao que retorna string JSON (formato esperado por tool_result)."""
    return json.dumps(executar_tool(nome, params), ensure_ascii=False)


__all__ = [
    "executar_tool", "executar_tool_json",
    "consultar_historico_paciente", "verificar_interacoes_medicamentosas",
    "agendar_teleconsulta", "ler_sinais_wearable",
]
