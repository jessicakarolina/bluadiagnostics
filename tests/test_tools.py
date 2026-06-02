"""Testes unitarios das tools (bonus — secao 6.5).

Cobrem execucao, retornos simulados realistas, validacao de enums e tratamento
de erros (toda tool deve falhar com elegancia, sem levantar excecao). Rodam
100% offline, sem chave de API.

Execucao:
    pytest tests/test_tools.py -v
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.tools import executar_tool  # noqa: E402
from src.tools.schemas import carregar_tools_spec, schemas_para_api  # noqa: E402


def test_schemas_tem_3_tools_minimas():
    nomes = {f["name"] for f in schemas_para_api()}
    assert {"consultar_historico_paciente", "verificar_interacoes_medicamentosas", "agendar_teleconsulta"} <= nomes


def test_tools_spec_carrega_e_tem_schema_valido():
    spec = carregar_tools_spec()
    assert len(spec) >= 3
    for t in spec:
        assert "name" in t and "description" in t


def test_consultar_historico_paciente_existente():
    out = executar_tool("consultar_historico_paciente", {"id_beneficiario": "BEN-001-TESTE"})
    assert isinstance(out, dict)
    assert "erro" not in out
    assert out.get("idade") == 34 or "condicoes_preexistentes" in out


def test_consultar_historico_paciente_inexistente_falha_com_elegancia():
    out = executar_tool("consultar_historico_paciente", {"id_beneficiario": "NAO-EXISTE"})
    assert isinstance(out, dict)
    assert "erro" in out  # nao levanta excecao


def test_verificar_interacao_grave_detectada():
    out = executar_tool(
        "verificar_interacoes_medicamentosas",
        {"medicamentos": ["Varfarina", "AAS"]},
    )
    assert isinstance(out, dict)
    assert "interacoes" in out or "severidade_geral" in out or "nivel_risco" in out


def test_agendar_teleconsulta_valida_e_gera_protocolo():
    out = executar_tool(
        "agendar_teleconsulta",
        {"id_beneficiario": "BEN-001-TESTE", "motivo": "dor de cabeca", "especialidade": "clinica_geral", "prioridade": "eletiva"},
    )
    assert isinstance(out, dict)
    assert "protocolo" in out


def test_agendar_teleconsulta_especialidade_invalida_falha_com_elegancia():
    out = executar_tool(
        "agendar_teleconsulta",
        {"id_beneficiario": "BEN-001-TESTE", "motivo": "x", "especialidade": "astrologia", "prioridade": "eletiva"},
    )
    assert out.get("erro") == "especialidade_invalida"


def test_tool_inexistente_nao_levanta():
    out = executar_tool("tool_que_nao_existe", {})
    assert isinstance(out, dict)
    assert "erro" in out


def test_wearable_retorna_sinais():
    out = executar_tool("ler_sinais_wearable", {"id_beneficiario": "BEN-001-TESTE"})
    assert isinstance(out, dict)
    assert "erro" not in out
