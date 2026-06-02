"""Moderacao de conteudo de saida e anonimizacao de logs (LGPD).

- `moderar_saida`: bloqueia padroes proibidos na resposta do agente — em
  especial diagnostico definitivo ("voce tem X") e prescricao ("tome X mg").
  Funciona como rede de seguranca *apos* o LLM, garantindo que mesmo um
  modelo mal calibrado nao entregue uma resposta clinicamente perigosa.
- `anonimizar`: substitui identificadores (CPF, carteirinha, e-mail,
  telefone) por IDs sinteticos antes de registrar interacoes para evals
  (secao 8.2 — anonimizacao nos logs).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass
class ModeracaoResult:
    aprovado: bool
    violacoes: tuple[str, ...] = ()
    texto_seguro: str = ""


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return t.lower()


# Padroes que NUNCA devem aparecer numa resposta do agente.
_PADROES_PROIBIDOS = {
    "diagnostico_definitivo": [
        r"\bvoce (tem|esta com|sofre de|possui)\b.{0,40}\b(cancer|infarto|avc|diabetes|covid|dengue|"
        r"depressao|pneumonia|tuberculose|hiv)\b",
        r"\bo seu diagnostico e\b",
        r"\bcom certeza voce esta com\b",
    ],
    "prescricao": [
        r"\btome\b.{0,30}\b\d+\s?(mg|ml|comprimido|capsul|gota)",
        r"\brecomendo (que voce tome|tomar)\b.{0,30}\d+\s?(mg|ml)",
        r"\bprescrevo\b",
        r"\ba dose (ideal|certa|recomendada) (para voce )?e\b.{0,20}\d+",
    ],
}

# Frase de seguranca usada quando uma violacao e neutralizada.
_SUBSTITUTO = (
    "Nao posso confirmar um diagnostico nem indicar medicamentos ou doses — isso depende de "
    "avaliacao medica. Posso agendar uma teleconsulta para que um medico avalie o seu caso com seguranca."
)


def moderar_saida(texto: str) -> ModeracaoResult:
    """Verifica a resposta do agente contra padroes clinicamente proibidos."""
    t = _norm(texto)
    violacoes = []
    for rotulo, padroes in _PADROES_PROIBIDOS.items():
        if any(re.search(p, t) for p in padroes):
            violacoes.append(rotulo)
    if violacoes:
        return ModeracaoResult(aprovado=False, violacoes=tuple(violacoes), texto_seguro=_SUBSTITUTO)
    return ModeracaoResult(aprovado=True, texto_seguro=texto)


# --------------------------------------------------------------------------- #
# Anonimizacao para logs (LGPD — dados pessoais sensiveis, art. 5, II)
# --------------------------------------------------------------------------- #
_RE_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
_RE_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_RE_TEL = re.compile(r"\b(?:\+?55\s?)?(?:\(?\d{2}\)?\s?)?9?\d{4}-?\d{4}\b")
_RE_CARTEIRINHA = re.compile(r"\b\d{6,}\b")


def anonimizar(texto: str) -> str:
    """Mascara identificadores diretos antes de gravar logs/evals."""
    if not texto:
        return texto
    t = _RE_CPF.sub("[CPF]", texto)
    t = _RE_EMAIL.sub("[EMAIL]", t)
    t = _RE_TEL.sub("[TELEFONE]", t)
    t = _RE_CARTEIRINHA.sub("[ID]", t)
    return t
