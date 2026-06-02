"""Interface de interacao do BluaDiagnostics (Streamlit).

Demonstra visualmente o fluxo conversacional completo (secao 6.2): chat com o
agente, documentos recuperados via RAG, tools acionadas e status dos guardrails
(red flag / escalada / moderacao). Funciona com qualquer provider configurado
em BLUA_LLM_PROVIDER (offline / ollama / anthropic).

Como rodar:
    streamlit run app/streamlit_app.py

O provider e os backends de RAG sao lidos das variaveis de ambiente (ver
.env.example). Por padrao roda em modo offline (gratuito, sem chave de API).
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import GOV, LLM, RAG  # noqa: E402
from src.graph import estado_inicial, run_lite  # noqa: E402
from src.tools.personas import PACIENTES  # noqa: E402

st.set_page_config(page_title="BluaDiagnostics", page_icon="🩺", layout="wide")


def _inicializar_estado():
    if "historico" not in st.session_state:
        st.session_state.historico = []  # lista de (role, texto)
    if "ultimo_estado" not in st.session_state:
        st.session_state.ultimo_estado = None


def _sidebar():
    with st.sidebar:
        st.header("🩺 BluaDiagnostics")
        st.caption("Check-up digital e prescricao inteligente — Care Plus")
        st.divider()

        pacientes = list(PACIENTES.keys())
        paciente = st.selectbox("Beneficiario (persona sintetica)", pacientes, index=0)
        p = PACIENTES[paciente]
        st.caption(f"**{p.get('nome', paciente)}** · {p.get('idade', '?')} anos")
        if p.get("condicoes_preexistentes"):
            st.caption("Condicoes: " + ", ".join(p["condicoes_preexistentes"]))

        st.divider()
        st.subheader("Configuracao")
        st.text(f"LLM provider: {LLM.provider}")
        st.text(f"Modelo: {LLM.model if LLM.provider != 'offline' else 'offline'}")
        st.text(f"Embeddings: {RAG.embedding_backend}")
        st.text(f"Vector store: {RAG.vector_store_backend}")

        st.divider()
        st.caption(
            "⚠️ Sistema academico com dados ficticios. Nao e dispositivo medico. "
            f"Em emergencia, ligue para o SAMU {GOV.telefone_samu}."
        )
        if st.button("🗑️ Limpar conversa"):
            st.session_state.historico = []
            st.session_state.ultimo_estado = None
            st.rerun()
        return paciente


def _render_guardrails(estado):
    if estado is None:
        return
    cols = st.columns(4)
    cols[0].metric("Intent", estado.get("intent") or "—")
    cols[1].metric("Agente final", estado.get("agente_atual") or "—")
    rf = "🔴 SIM" if estado.get("red_flag") else "🟢 nao"
    cols[2].metric("Red flag", rf)
    esc = "🚨 SIM" if estado.get("escalada") else "🟢 nao"
    cols[3].metric("Escalada", esc)

    docs = estado.get("contexto_rag") or []
    if docs:
        with st.expander(f"📚 Documentos recuperados via RAG ({len(docs)})"):
            for d in docs:
                st.markdown(f"**{d.get('fonte', 'base')}** · score {d.get('score', 0)}")
                st.caption(d.get("texto", "")[:400])

    tools = estado.get("tool_calls") or []
    if tools:
        with st.expander(f"🛠️ Tools acionadas ({len(tools)})"):
            for t in tools:
                st.markdown(f"**{t.get('tool')}**")
                st.json({"input": t.get("input"), "output": t.get("output")}, expanded=False)


def main():
    _inicializar_estado()
    paciente = _sidebar()

    st.title("Converse com a Blua")
    st.caption("Descreva sintomas, tire duvidas sobre medicacoes ou agende uma teleconsulta.")

    for role, texto in st.session_state.historico:
        with st.chat_message(role):
            st.markdown(texto)

    entrada = st.chat_input("Como voce esta se sentindo hoje?")
    if entrada:
        st.session_state.historico.append(("user", entrada))
        with st.chat_message("user"):
            st.markdown(entrada)

        with st.chat_message("assistant"):
            with st.spinner("Analisando com seguranca clinica..."):
                estado = run_lite(estado_inicial(entrada, paciente_id=paciente))
            resposta = estado.get("resposta") or "Desculpe, nao consegui processar agora."
            st.markdown(resposta)
        st.session_state.historico.append(("assistant", resposta))
        st.session_state.ultimo_estado = estado

    if st.session_state.ultimo_estado:
        st.divider()
        st.subheader("Transparencia do fluxo (ultima resposta)")
        _render_guardrails(st.session_state.ultimo_estado)


if __name__ == "__main__":
    main()
