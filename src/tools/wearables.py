"""Tool (bonus): ler_sinais_wearable.

Le sinais vitais simulados de wearables para enriquecer o check-up digital
(secao 6.5 — integracao simulada com wearables). Retorna JSON mockado coerente
com a persona, incluindo um campo `alerta` quando os valores saem da faixa.
"""
from __future__ import annotations

from typing import Any

from .personas import PACIENTES

# Snapshots simulados por beneficiario.
_SINAIS: dict[str, dict] = {
    "BEN-001-TESTE": {
        "frequencia_cardiaca_bpm": 78,
        "pressao_estimada_mmhg": "136/87",
        "spo2_pct": 97,
        "passos_hoje": 4200,
        "sono_horas": 6.5,
    },
    "BEN-002-TESTE": {
        "frequencia_cardiaca_bpm": 71,
        "pressao_estimada_mmhg": "128/80",
        "spo2_pct": 96,
        "passos_hoje": 2800,
        "sono_horas": 7.0,
    },
    "BEN-003-TESTE": {
        "frequencia_cardiaca_bpm": 64,
        "pressao_estimada_mmhg": "118/76",
        "spo2_pct": 99,
        "passos_hoje": 9100,
        "sono_horas": 8.0,
    },
}


def _avaliar_alertas(sinais: dict) -> list[str]:
    alertas = []
    fc = sinais.get("frequencia_cardiaca_bpm", 0)
    if fc > 120:
        alertas.append("frequencia_cardiaca_elevada")
    if sinais.get("spo2_pct", 100) < 92:
        alertas.append("saturacao_baixa")
    sist = int(str(sinais.get("pressao_estimada_mmhg", "0/0")).split("/")[0] or 0)
    if sist >= 160:
        alertas.append("pressao_elevada")
    return alertas


def ler_sinais_wearable(id_beneficiario: str, fonte: str = "apple_health") -> dict[str, Any]:
    """Le sinais vitais simulados do wearable do beneficiario."""
    sinais = _SINAIS.get(id_beneficiario)
    if sinais is None:
        if id_beneficiario not in PACIENTES:
            return {"erro": "paciente_nao_encontrado", "mensagem": f"Beneficiario {id_beneficiario} nao localizado."}
        return {"erro": "sem_dados_wearable", "mensagem": "Nenhum dispositivo vinculado a este beneficiario."}
    return {
        "id_beneficiario": id_beneficiario,
        "fonte": fonte,
        "coletado_em": "2026-06-01T08:00:00-03:00",
        **sinais,
        "alerta": _avaliar_alertas(sinais),
    }
