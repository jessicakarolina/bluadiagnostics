"""Tool: verificar_interacoes_medicamentosas.

Verifica interacoes entre 2+ farmacos contra uma base simulada e retorna o
maior nivel de risco encontrado (baixo/moderado/alto/contraindicado) com
recomendacao. Tambem cruza com alergias do paciente quando o id e fornecido.
"""
from __future__ import annotations

from itertools import combinations
from typing import Any

from .personas import PACIENTES

# Base simulada de interacoes (par ordenado alfabeticamente -> dados).
_INTERACOES: dict[tuple[str, str], dict] = {
    ("dipirona", "ibuprofeno"): {
        "nivel_risco": "moderado",
        "descricao": "Uso concomitante pode aumentar risco de lesao gastrointestinal.",
        "recomendacao": "Evitar uso prolongado conjunto sem orientacao medica.",
    },
    ("ibuprofeno", "losartana"): {
        "nivel_risco": "alto",
        "descricao": "AINEs reduzem o efeito anti-hipertensivo da losartana e elevam risco renal.",
        "recomendacao": "Evitar. Consulte o medico antes de usar anti-inflamatorios.",
    },
    ("alcool", "metformina"): {
        "nivel_risco": "alto",
        "descricao": "Alcool potencializa risco de acidose latica em uso de metformina.",
        "recomendacao": "Evitar consumo de alcool durante o tratamento.",
    },
    ("ibuprofeno", "omeprazol"): {
        "nivel_risco": "baixo",
        "descricao": "Combinacao frequentemente usada; omeprazol protege a mucosa gastrica.",
        "recomendacao": "Geralmente segura, mas confirme com seu medico.",
    },
}

_ORDEM_RISCO = {"baixo": 1, "moderado": 2, "alto": 3, "contraindicado": 4}


def _chave(a: str, b: str) -> tuple[str, str]:
    return tuple(sorted((a.strip().lower(), b.strip().lower())))  # type: ignore[return-value]


def verificar_interacoes_medicamentosas(
    medicamentos: list[str], id_beneficiario: str | None = None
) -> dict[str, Any]:
    """Verifica interacoes entre os medicamentos informados.

    Parametros:
        medicamentos: lista (>=2) de nomes/principios ativos.
        id_beneficiario: opcional; se informado, cruza com alergias do cadastro.
    """
    meds = [m for m in (medicamentos or []) if m and m.strip()]
    if len(meds) < 2:
        return {
            "erro": "parametros_insuficientes",
            "mensagem": "Informe pelo menos 2 medicamentos para verificar interacoes.",
        }

    encontradas = []
    for a, b in combinations(meds, 2):
        dado = _INTERACOES.get(_chave(a, b))
        if dado:
            encontradas.append({"par": [a, b], **dado})

    # Cruzamento com alergias do paciente.
    alertas_alergia = []
    if id_beneficiario and id_beneficiario in PACIENTES:
        alergias = [a.lower() for a in PACIENTES[id_beneficiario].get("alergias", [])]
        for m in meds:
            if any(m.lower() in a or a.split()[0] in m.lower() for a in alergias):
                alertas_alergia.append(m)

    if not encontradas and not alertas_alergia:
        return {
            "medicamentos_avaliados": meds,
            "nivel_risco_geral": "baixo",
            "interacoes": [],
            "alertas_alergia": [],
            "recomendacao": "Nao foram encontradas interacoes relevantes na base. Confirme com o medico.",
        }

    risco_geral = "baixo"
    for it in encontradas:
        if _ORDEM_RISCO[it["nivel_risco"]] > _ORDEM_RISCO[risco_geral]:
            risco_geral = it["nivel_risco"]
    if alertas_alergia:
        risco_geral = "contraindicado"

    return {
        "medicamentos_avaliados": meds,
        "nivel_risco_geral": risco_geral,
        "interacoes": encontradas,
        "alertas_alergia": alertas_alergia,
        "recomendacao": "Reveja com seu medico antes de combinar os medicamentos.",
    }
