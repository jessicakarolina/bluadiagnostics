"""Personas sinteticas de beneficiarios Care Plus.

Dados 100% ficticios (mockados) usados pelas tools para simular o backend
real. Documentado no README conforme orientacao do FAQ do Challenge.
Nenhum dado e PII real (LGPD).
"""
from __future__ import annotations

PACIENTES: dict[str, dict] = {
    "BEN-001-TESTE": {
        "nome": "Maria (paciente de teste)",
        "idade": 34,
        "sexo": "F",
        "condicoes_preexistentes": ["Hipertensao arterial sistemica"],
        "alergias": ["Penicilina", "AAS (acido acetilsalicilico)"],
        "medicamentos_uso_continuo": [
            {"nome": "Losartana 50mg", "posologia": "1 comprimido ao dia"},
        ],
        "ultimas_consultas": [
            {"data": "2026-03-12", "especialidade": "Clinica Geral", "medico": "Dr. Joao"},
        ],
        "exames_recentes": [
            {"data": "2026-03-12", "tipo": "Aferição de pressão", "resultado": "138/88 mmHg"},
        ],
    },
    "BEN-002-TESTE": {
        "nome": "Joao (paciente de teste)",
        "idade": 67,
        "sexo": "M",
        "condicoes_preexistentes": ["Diabetes tipo 2", "Dislipidemia"],
        "alergias": [],
        "medicamentos_uso_continuo": [
            {"nome": "Metformina 850mg", "posologia": "1 comprimido com almoco e jantar"},
            {"nome": "Atorvastatina 20mg", "posologia": "1 comprimido a noite"},
        ],
        "ultimas_consultas": [
            {"data": "2026-02-20", "especialidade": "Endocrinologia", "medico": "Dra. Ferreira"},
        ],
        "exames_recentes": [
            {"data": "2026-02-18", "tipo": "Hemoglobina glicada", "resultado": "7.1%"},
        ],
    },
    "BEN-003-TESTE": {
        "nome": "Ana (paciente de teste)",
        "idade": 28,
        "sexo": "F",
        "condicoes_preexistentes": [],
        "alergias": ["Dipirona"],
        "medicamentos_uso_continuo": [],
        "ultimas_consultas": [
            {"data": "2025-12-05", "especialidade": "Clinica Geral", "medico": "Dr. Silva"},
        ],
        "exames_recentes": [],
    },
}

PACIENTE_PADRAO = "BEN-001-TESTE"
