"""Tool: agendar_teleconsulta.

Agenda uma teleconsulta com medico da rede Care Plus. Em producao chamaria o
sistema de agenda; aqui gera um protocolo deterministico e dados ficticios.
Valida especialidade e prioridade contra os enums do contrato.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any

_ESPECIALIDADES = {
    "clinica_geral", "cardiologia", "endocrinologia", "psiquiatria",
    "ginecologia", "pediatria", "ortopedia", "dermatologia",
}
_PRIORIDADES = {"eletiva", "prioritaria", "urgente"}

_MEDICO_POR_ESP = {
    "clinica_geral": "Dr. Carlos Mendes",
    "cardiologia": "Dra. Helena Prado",
    "psiquiatria": "Dr. Rafael Lima",
    "endocrinologia": "Dra. Ferreira",
    "pediatria": "Dra. Sofia Alves",
    "ginecologia": "Dra. Marina Costa",
    "ortopedia": "Dr. Bruno Tavares",
    "dermatologia": "Dr. Andre Souza",
}

# Tempo de espera por prioridade (em horas) — coerente com a politica simulada.
_ESPERA_HORAS = {"urgente": 0.25, "prioritaria": 4, "eletiva": 48}


def agendar_teleconsulta(
    id_beneficiario: str,
    motivo: str,
    especialidade: str = "clinica_geral",
    prioridade: str = "eletiva",
    preferencia_horario: str = "qualquer",
) -> dict[str, Any]:
    """Agenda teleconsulta para o beneficiario.

    Parametros:
        id_beneficiario: ID do beneficiario.
        motivo: motivo resumido (max 200 chars; sem dados sensiveis desnecessarios).
        especialidade: enum de especialidades Care Plus.
        prioridade: eletiva | prioritaria | urgente.
        preferencia_horario: manha | tarde | noite | qualquer.
    """
    if especialidade not in _ESPECIALIDADES:
        return {"erro": "especialidade_invalida", "mensagem": f"Especialidade '{especialidade}' nao reconhecida.",
                "especialidades_validas": sorted(_ESPECIALIDADES)}
    if prioridade not in _PRIORIDADES:
        prioridade = "eletiva"

    motivo = (motivo or "Consulta").strip()[:200]
    agora = datetime.now(timezone.utc).astimezone()
    horario = agora + timedelta(hours=_ESPERA_HORAS[prioridade])

    semente = f"{id_beneficiario}|{especialidade}|{horario.isoformat()}"
    sufixo = int(hashlib.sha256(semente.encode()).hexdigest(), 16) % 100000
    protocolo = f"TELE-2026-{sufixo:05d}"

    return {
        "status": "confirmado",
        "protocolo": protocolo,
        "data_hora": horario.replace(microsecond=0).isoformat(),
        "medico": _MEDICO_POR_ESP.get(especialidade, "Dr. Carlos Mendes"),
        "especialidade": especialidade,
        "prioridade": prioridade,
        "motivo": motivo,
        "preferencia_horario": preferencia_horario,
        "link_consulta": f"https://teleconsulta.careplus.com.br/sala/{protocolo}",
        "instrucoes": "Acesse o link 5 minutos antes do horario. Tenha documentos e medicamentos em maos.",
    }
