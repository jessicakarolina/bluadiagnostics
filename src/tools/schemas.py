"""Contratos (JSON Schema) das tools expostas via function calling.

Os schemas sao a fonte unica da verdade do contrato e ficam em
`tools_spec/tools_spec.json` (reaproveitado da Sprint 1 e expandido aqui).
Esta funcao monta a lista no formato aceito pela API Anthropic / Ollama,
removendo campos meramente documentais (ex.: `comportamento_simulado`).
"""
from __future__ import annotations

import json
from pathlib import Path

from ..config import ROOT_DIR

# Schemas adicionais (bonus) nao presentes no tools_spec.json da Sprint 1.
_SCHEMAS_EXTRA = [
    {
        "name": "buscar_protocolo_clinico",
        "description": (
            "Busca trechos relevantes na base de conhecimento clinica (protocolos de "
            "triagem, bulas resumidas, cartilhas e politicas Care Plus) via RAG. Use para "
            "fundamentar orientacoes educativas em fontes validadas, evitando alucinacao."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "consulta": {"type": "string", "description": "Termo ou pergunta a buscar na base."},
                "top_k": {"type": "integer", "description": "Numero de trechos a retornar.", "default": 4},
            },
            "required": ["consulta"],
        },
    },
    {
        "name": "ler_sinais_wearable",
        "description": (
            "Le sinais vitais simulados de wearables do beneficiario (Apple Health, Google "
            "Fit, Oura) para enriquecer o check-up digital. Retorna frequencia cardiaca, "
            "pressao estimada, SpO2, passos e sono recentes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "id_beneficiario": {"type": "string", "description": "ID do beneficiario."},
                "fonte": {
                    "type": "string",
                    "enum": ["apple_health", "google_fit", "oura"],
                    "default": "apple_health",
                },
            },
            "required": ["id_beneficiario"],
        },
    },
]


def carregar_tools_spec() -> list[dict]:
    """Le os contratos das 3 tools obrigatorias do tools_spec.json."""
    caminho = ROOT_DIR / "tools_spec" / "tools_spec.json"
    spec = json.loads(Path(caminho).read_text(encoding="utf-8"))
    return spec["tools"]


def schemas_para_api() -> list[dict]:
    """Retorna a lista de tools (obrigatorias + bonus) no formato da API.

    Mantem apenas `name`, `description` e `input_schema` — os campos
    `comportamento_simulado` sao documentais e nao vao para o modelo.
    """
    tools = []
    for t in carregar_tools_spec():
        tools.append(
            {"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]}
        )
    tools.extend(_SCHEMAS_EXTRA)
    return tools
