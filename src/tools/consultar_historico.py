"""Tool: consultar_historico_paciente.

Retorna o historico clinico simulado do beneficiario. Em producao chamaria a
API da rede credenciada; aqui le das personas sinteticas. Trata o caso de
paciente nao encontrado de forma elegante (sem travar o agente).
"""
from __future__ import annotations

from typing import Any

from .personas import PACIENTES

_CAMPOS_PADRAO = ["condicoes_preexistentes", "alergias", "medicamentos_uso_continuo"]


def consultar_historico_paciente(id_beneficiario: str, campos: list[str] | None = None) -> dict[str, Any]:
    """Consulta historico clinico do beneficiario.

    Parametros:
        id_beneficiario: ID do beneficiario na rede Care Plus.
        campos: subconjunto de campos a retornar (default: condicoes, alergias,
            medicamentos em uso).
    """
    paciente = PACIENTES.get(id_beneficiario)
    if paciente is None:
        return {
            "erro": "paciente_nao_encontrado",
            "mensagem": (
                f"Nao localizei o beneficiario {id_beneficiario}. Verifique se o cadastro "
                "esta ativo ou prossiga com a orientacao geral."
            ),
        }
    campos = campos or _CAMPOS_PADRAO
    resultado: dict[str, Any] = {"id_beneficiario": id_beneficiario}
    for campo in campos:
        if campo in paciente:
            resultado[campo] = paciente[campo]
    return resultado
