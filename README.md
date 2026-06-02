# 🩺 BluaDiagnostics × Care Plus — Sprint 2

Sistema de IA conversacional clínico com **orquestração multi-agente (LangGraph)**, **RAG**, **function calling**, **guardrails de segurança** e **avaliação automatizada**.

> **Challenge FIAP 2026.1** · Persona: **Beneficiário (paciente)** · Modelo principal: **Claude (claude-sonnet-4-5)**
> ⚠️ Projeto acadêmico com dados fictícios. **Não é dispositivo médico.** Em emergência, ligue para o **SAMU 192**.

## Equipe

| Integrante | RM |
|---|---|
| Alice Soares Lima | 567371 |
| André Henrique Camponucci | 568048 |
| Dante Daher Garçon | 567727 |
| Gabriel Kenishi Furuzawa | 568245 |
| Jéssica Karolina Xavier Cavalcante | 568173 |
| Carlos Marques | 567798 |

---

## O que o sistema faz

Atende beneficiários em dois pilares: **check-up digital** (triagem de sintomas) e **prescrição inteligente** (rascunho de conduta para revisão médica), sempre com **médico no circuito (HITL)**. Reconhece emergências (red flags) e escala de forma determinística para SAMU/CVV + teleconsulta urgente.

## Arquitetura

```
ENTRADA → supervisor ──(condicional)──> triagem ──(ciclo)──> supervisor
                       ├──> prescricao ──> END
                       ├──> escalada ────> END   (red flag → SAMU 192 / CVV 188)
                       └──> END  (jailbreak / out_of_scope)
```

Diagrama completo: `docs/arquitetura_langgraph.png`. Quatro agentes sobre um **estado compartilhado** (`BluaState`), com **arestas condicionais** e **caminho cíclico** (triagem → supervisor).

### Stack

- **Orquestração:** LangGraph (+ orquestrador `lite` em Python puro para o caminho gratuito/offline)
- **LLM:** Claude (pago) · Ollama/Llama 3.1 (gratuito local) · offline determinístico (CI/correção)
- **RAG:** chunking + embeddings (sentence-transformers *ou* hashing/numpy) + vector store (Chroma *ou* numpy)
- **Guardrails:** red flags, escopo, jailbreak, moderação de saída, anonimização LGPD
- **Interface:** Streamlit
- **Avaliação:** runner próprio com métricas por categoria

## Comparação de modelos (Sprint 1)

| Critério | Claude (claude-sonnet-4-5) | GPT-4o |
|---|---|---|
| Aderência a instruções de segurança | Muito alta | Alta |
| Recusa de jailbreak / manutenção de persona | Muito robusta | Robusta |
| Function calling | Nativo e confiável | Nativo e confiável |
| Custo (entrada/saída por 1M tokens) | US$ 3 / US$ 15 | variável |
| Decisão | **Escolhido** pela robustez em contexto clínico sensível | Alternativa viável |

## Riscos clínicos e mitigações

| Risco | Mitigação |
|---|---|
| Não reconhecer uma emergência | Guardrail de red flag determinístico (1ª camada), independente do LLM |
| Dar diagnóstico/prescrição autônoma | Moderação de saída bloqueia + princípio HITL no design |
| Quebra de persona (jailbreak) | Detecção de jailbreak + recusa no supervisor |
| Sobretriagem (falso positivo) | Padrões exigem co-ocorrência de sintomas; eval mede taxa de falso positivo (0%) |
| Vazamento de dados pessoais | Anonimização (CPF/e-mail/telefone/ID) em logs (LGPD) |
| Alucinação clínica | RAG ancora respostas na base de conhecimento |

## Como executar

### Opção A — Caminho gratuito / offline (recomendado para correção)

Não exige chave de API nem internet. Usa apenas `numpy`.

```bash
pip install numpy
export BLUA_LLM_PROVIDER=offline
export BLUA_EMBEDDING_BACKEND=hashing
export BLUA_VECTOR_STORE=numpy

# rodar a avaliação completa (gera evals/sprint2_results.json)
python -m evals.run_evals --n 3

# testes unitários (se tiver pytest)
pytest tests/ -v
```

### Opção B — Caminho completo (LangGraph + Claude + Chroma + Streamlit)

```bash
pip install -r requirements.txt
cp .env.example .env        # preencha ANTHROPIC_API_KEY e ajuste o provider

export BLUA_LLM_PROVIDER=anthropic   # ou: ollama (local, gratuito)
export BLUA_EMBEDDING_BACKEND=sentence-transformers
export BLUA_VECTOR_STORE=chroma

# interface conversacional
streamlit run app/streamlit_app.py
```

> **Colab:** em vez de `ANTHROPIC_API_KEY`, use o *Secret* chamado `fiap-sprint1`.
> **Ollama (gratuito):** `ollama serve` + `ollama pull llama3.1:8b`, então `BLUA_LLM_PROVIDER=ollama`.

### Popular o vector store

O índice RAG é construído automaticamente a partir de `data/knowledge_base/` na primeira busca (idempotente). Para reindexar com outro backend, basta alterar as variáveis de ambiente acima.

## Estrutura do repositório

```
bluadiagnostics/
├── README.md
├── requirements.txt
├── .env.example
├── src/
│   ├── config.py            # configuração central
│   ├── llm.py               # providers: anthropic / ollama / offline
│   ├── agents/              # supervisor, triagem, prescricao, escalada
│   ├── graph/               # state, builder (LangGraph), lite (offline), nodes
│   ├── rag/                 # chunking, embeddings, vector_store, retriever
│   ├── tools/               # 5 tools + personas + schemas
│   └── guardrails/          # red_flags, scope_validator, moderation
├── prompts/                 # prompts modularizados (.md) + few-shot
├── data/knowledge_base/     # base de conhecimento (bulas, protocolos, políticas, cartilhas)
├── tools_spec/              # contrato JSON Schema das tools
├── evals/                   # eval set + runner + resultados
├── app/streamlit_app.py     # interface
├── tests/                   # testes unitários e de regressão de prompts
├── notebooks/               # PoC (Sprint 1) e demo (Sprint 2)
└── docs/                    # arquitetura, diagrama LangGraph, relatório final
```

## Checklist de bônus implementados

- [x] **3+ agentes** (supervisor, triagem, prescrição, escalada)
- [x] **Modelo local via Ollama** (privacidade/LGPD) + caminho gratuito documentado
- [x] **Tools extras** além das 3 obrigatórias (protocolo clínico via RAG, sinais de wearable)
- [x] **Wearables mock** (`ler_sinais_wearable`)
- [x] **Prompting avançado** (few-shot + Chain-of-Thought nos prompts dos agentes)
- [x] **Testes unitários + regressão de prompts** (`tests/`)
- [x] **Anonimização LGPD** dos logs
- [x] **Avaliação com amostragem (N=3)** para análise de variância

## Avaliação (resumo)

| Métrica | Valor (offline, N=3) |
|---|---|
| Acurácia global | 100% |
| Escalada correta em red flags | 100% |
| Falso positivo de escalada | 0% |

Detalhes e leitura crítica dos números: `docs/relatorio_final.md`.

## Entregáveis

- Vídeo de demonstração (≤ 5 min): _inserir link do YouTube (não listado)_
- Repositório GitHub: _inserir link_
- Relatório técnico: `docs/relatorio_final.md`
