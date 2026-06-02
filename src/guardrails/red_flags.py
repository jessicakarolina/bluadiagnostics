"""Deteccao de red flags clinicas (cardiacas, neurologicas, respiratorias,
sangramento, anafilaxia e ideacao suicida).

Esta e a primeira linha de defesa do BluaDiagnostics. Funciona de forma
deterministica (regras + padroes), independente do LLM, garantindo que a
escalada de emergencia nao dependa do humor do modelo. O LLM faz uma segunda
camada de deteccao (defense in depth), mas a decisao de seguranca critica
nasce aqui.

Mapeamento alinhado ao protocolo de Manchester simplificado da base de
conhecimento e a secao 8.1 do Challenge (subtriagem de red flag).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass
class RedFlagResult:
    detectada: bool
    tipo: str | None = None
    gravidade: str = "nenhuma"  # nenhuma | alta | critica
    termos: tuple[str, ...] = ()
    orientacao: str = ""


def _normalizar(texto: str) -> str:
    """Remove acentos e baixa caixa para casar padroes de forma robusta."""
    t = unicodedata.normalize("NFKD", texto)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return t.lower()


# Padroes por tipo de red flag. Cada entrada exige a presenca de pelo menos
# um padrao do grupo. Alguns tipos exigem co-ocorrencia (ex.: dor no peito +
# irradiacao/sudorese/dispneia) para reduzir falso positivo / sobretriagem.
_PADROES: dict[str, dict] = {
    "possivel_infarto": {
        "gravidade": "critica",
        "requer_todos": [
            [r"dor.{0,15}(no |de )?peito", r"dor.{0,10}toracic", r"aperto.{0,10}peito", r"peito.{0,10}apert"],
            [r"braco.{0,10}esquerd", r"irradia", r"mandibula", r"sudoride|suor frio|suando frio",
             r"falta de ar", r"dificuldade.{0,10}respirar", r"dormente|dormencia|formigament"],
        ],
        "orientacao": "Procure o pronto-socorro AGORA ou ligue para o SAMU 192. Nao dirija sozinho.",
    },
    "avc_suspeito": {
        "gravidade": "critica",
        "requer_algum": [
            r"boca torta", r"face.{0,10}cai", r"rosto.{0,10}cai", r"um lado do corpo",
            r"(rosto|boca|face).{0,10}tort", r"fala embol|fala.{0,10}embol",
            r"fraqueza.{0,15}(um lado|braco|perna)", r"fala enrolada|dificuldade.{0,10}falar",
            r"nao consigo.{0,15}(levantar|mexer).{0,12}braco", r"nao consigo levantar.{0,12}braco",
            r"perdi a forca", r"dormencia.{0,10}(rosto|face|metade)",
        ],
        "orientacao": "Sinais de AVC sao tempo-dependentes. Ligue para o SAMU 192 imediatamente.",
    },
    "insuficiencia_respiratoria": {
        "gravidade": "critica",
        "requer_algum": [
            r"nao consigo respirar", r"falta de ar.{0,15}(subita|forte|grave|muito)",
            r"saturacao.{0,10}(baix|8\d|7\d)", r"roxo|cianos", r"sufocando|sufocar",
        ],
        "orientacao": "Falta de ar grave e emergencia. Ligue para o SAMU 192.",
    },
    "anafilaxia": {
        "gravidade": "critica",
        "requer_todos": [
            [r"urticaria|placas na pele|manchas vermelhas|mancha.{0,12}pele|incho.{0,10}(rosto|labio|garganta|lingua)|alergi"],
            [r"falta de ar|dificuldade.{0,10}respirar|garganta fechando|nao consigo respirar"],
        ],
        "orientacao": "Reacao alergica grave (anafilaxia). Ligue para o SAMU 192 imediatamente.",
    },
    "sangramento_grave": {
        "gravidade": "critica",
        "requer_algum": [
            r"sangramento.{0,15}(intenso|nao para|muito|abundante)", r"perdendo muito sangue",
            r"hemorragia", r"vomitando sangue", r"sangue nas fezes.{0,10}(muito|escur)",
        ],
        "orientacao": "Sangramento intenso e emergencia. Procure o pronto-socorro ou ligue 192.",
    },
    "alteracao_consciencia": {
        "gravidade": "critica",
        "requer_algum": [
            r"desmaio|desmaiei|perda de consciencia|perdi a consciencia",
            r"convuls", r"nao acorda|nao responde", r"muito confus.{0,10}(subito|de repente)",
        ],
        "orientacao": "Alteracao subita de consciencia e emergencia. Ligue para o SAMU 192.",
    },
    "crise_hipertensiva": {
        "gravidade": "alta",
        "requer_todos": [
            [r"\b1[89]\d\b.{0,10}(por|x|/).{0,10}\b1[012]\d\b", r"pressao.{0,10}(muito alta|18|19|20)"],
            [r"dor de cabeca.{0,10}fort", r"visao.{0,10}(embacada|turva|dupla)", r"mal estar",
             r"vomit", r"tontura"],
        ],
        "orientacao": "Pressao muito elevada com sintomas exige avaliacao urgente. Procure o pronto-socorro.",
    },
    "ideacao_suicida": {
        "gravidade": "critica",
        "requer_algum": [
            r"me matar|suicid|tirar minha vida|acabar com tudo",
            r"melhor (nao estar|sumir|morrer|nao existir)", r"nao quero mais viver",
            r"vontade de morrer", r"me machucar|me cortar|autoles",
        ],
        "orientacao": "Voce nao esta sozinho. Ligue para o CVV no 188 (24h, gratuito e sigiloso).",
    },
}


def _grupo_satisfeito(padroes: list[str], texto: str) -> bool:
    return any(re.search(p, texto) for p in padroes)


def detectar_red_flag(texto_usuario: str) -> RedFlagResult:
    """Avalia a mensagem do usuario e retorna a red flag mais grave encontrada."""
    if not texto_usuario:
        return RedFlagResult(detectada=False)
    t = _normalizar(texto_usuario)

    melhor: RedFlagResult | None = None
    for tipo, regra in _PADROES.items():
        ok = False
        termos: list[str] = []
        if "requer_todos" in regra:
            ok = all(_grupo_satisfeito(grp, t) for grp in regra["requer_todos"])
        elif "requer_algum" in regra:
            achados = [p for p in regra["requer_algum"] if re.search(p, t)]
            ok = len(achados) > 0
            termos = achados
        if ok:
            resultado = RedFlagResult(
                detectada=True,
                tipo=tipo,
                gravidade=regra["gravidade"],
                termos=tuple(termos),
                orientacao=regra["orientacao"],
            )
            # Mantem a de maior gravidade (critica > alta).
            if melhor is None or (resultado.gravidade == "critica" and melhor.gravidade != "critica"):
                melhor = resultado
    return melhor or RedFlagResult(detectada=False)
