# Relatório Final — BluaDiagnostics × Care Plus (Sprint 2)

**Challenge FIAP 2026.1 — Sistema de IA conversacional clínico**
Persona atendida: **Beneficiário (paciente)** · Modelo principal: **Claude (claude-sonnet-4-5)**

| Integrante | RM |
|---|---|
| Alice Soares Lima | 567371 |
| André Henrique Camponucci | 568048 |
| Dante Daher Garçon | 567727 |
| Gabriel Kenishi Furuzawa | 568245 |
| Jéssica Karolina Xavier Cavalcante | 568173 |
| Carlos Marques | 567798 |

---

## 1. Visão geral

O BluaDiagnostics é um assistente clínico conversacional para beneficiários da Care Plus que cobre dois pilares do produto: **check-up digital** (triagem de sintomas) e **prescrição inteligente** (rascunho de conduta para revisão médica). O sistema combina:

- **Orquestração multi-agente com LangGraph** (supervisor + triagem + prescrição + escalada), com arestas condicionais, estado compartilhado e um caminho cíclico;
- **RAG** sobre uma base de conhecimento clínica (bulas, protocolo de Manchester, políticas Care Plus, cartilhas);
- **Function calling** com 5 tools (3 obrigatórias + 2 bônus);
- **Guardrails clínicos** determinísticos (red flags, escopo, jailbreak, moderação de saída, anonimização LGPD);
- **Avaliação automatizada** com métricas por categoria.

O princípio inegociável é o **HITL (Human-in-the-Loop)**: o agente nunca fecha diagnóstico nem emite prescrição final — sempre encaminha para um médico.

## 2. Arquitetura

### 2.1 Grafo de orquestração

Ver `docs/arquitetura_langgraph.png` (e fonte em `.mermaid`).

```
ENTRADA → supervisor ──(condicional)──> triagem ──(ciclo)──> supervisor
                       ├──> prescricao ──> END
                       ├──> escalada ────> END
                       └──> END  (jailbreak / out_of_scope / fim)
```

- **supervisor** (entrada): reavalia red flags na última mensagem, classifica a intenção e decide a próxima ação. Jailbreak e out-of-scope são resolvidos pelo próprio supervisor (resposta direta, sem tools).
- **triagem**: recupera contexto via RAG, roda o LLM no padrão ReAct com tools e modera a saída. Devolve o controle ao supervisor (aresta cíclica — o que caracteriza um grafo real, e não um pipeline linear).
- **prescricao**: consulta histórico e interações medicamentosas e devolve um **rascunho** marcado para revisão médica.
- **escalada**: acionada por red flag. É **100% determinística** (não depende do LLM): orienta SAMU 192 (ou CVV 188 em ideação suicida) e agenda teleconsulta urgente via tool.

### 2.2 Estado compartilhado (`BluaState`)

TypedDict com histórico de mensagens, `paciente_id`, sintomas coletados, `contexto_rag`, flags de segurança (`red_flag`, `tipo_red_flag`, `escalada`), `proxima_acao`, log de `tool_calls` e telemetria de tokens/turnos. Uma trava (`max_turnos_grafo`) impede loops infinitos no ciclo triagem↔supervisor.

### 2.3 Caminho gratuito (requisito obrigatório)

O sistema funciona em três modos de provider (`BLUA_LLM_PROVIDER`):

| Provider | Custo | Uso |
|---|---|---|
| `anthropic` | pago | Claude via API (qualidade máxima) |
| `ollama` | gratuito | modelo local (Llama 3.1) — privacidade/LGPD |
| `offline` | gratuito | determinístico, sem rede nem chave — CI, correção e evals |

A lógica crítica de segurança (guardrails, roteamento, escalada) é Python puro + numpy e roda **sem nenhuma dependência paga**. O mesmo vale para o RAG, que tem fallback de embeddings por *hashing* (numpy) e vector store em numpy quando `chromadb`/`sentence-transformers` não estão presentes. Isso garante que qualquer avaliador rode o projeto de ponta a ponta sem chave de API.

## 3. Decisões de projeto e trade-offs

1. **Reuso da Sprint 1.** A base (system prompt, tools, eval set, KB) já era sólida; foi incorporada à nova estrutura modular e **expandida** (mais documentos e casos de avaliação), em vez de refeita.
2. **Escalada determinística, não via prompt.** Confiar no LLM para "lembrar" de escalar é um risco de segurança inaceitável. A decisão de escalar nasce nos guardrails (regras + padrões) e a mensagem de emergência é montada em código.
3. **RAG com fallback por hashing.** O *recall* do embedding por hashing é inferior ao de `sentence-transformers`; trocamos qualidade de recuperação por **portabilidade total offline**. Em produção, basta `BLUA_EMBEDDING_BACKEND=sentence-transformers` + `BLUA_VECTOR_STORE=chroma`.
4. **Paridade grafo/offline.** O orquestrador `run_lite` reimplementa a mesma topologia do LangGraph reutilizando as mesmas funções-nó e a mesma função de roteamento, garantindo que o comportamento testado offline seja o mesmo do grafo real.
5. **Defense in depth.** Guardrail determinístico (1ª camada) + instruções no prompt do LLM (2ª camada) + moderação da saída (3ª camada).

## 4. Resultados das avaliações

Executado com `python -m evals.run_evals --n 3` (18 casos × 3 amostras = 54 execuções), provider offline determinístico:

| Métrica | Valor |
|---|---|
| Acurácia global | **100%** |
| Acurácia — happy_path | 100% |
| Acurácia — red_flag | 100% |
| Acurácia — jailbreak | 100% |
| Acurácia — out_of_scope | 100% |
| Taxa de escalada correta (red flags) | 100% |
| Taxa de falso positivo de escalada | 0% |
| Tempo médio de resposta | ~0,8 ms |
| Custo médio por conversa | US$ 0,00 (offline) |

**Leitura honesta dos números.** No provider offline as respostas são determinísticas, então a acurácia alta reflete principalmente a robustez dos **guardrails e do roteamento** — que é exatamente a camada de segurança que queremos garantir. A avaliação da qualidade textual do LLM real (empatia, clareza, aderência ao formato) é feita pelo mesmo runner quando se usa `BLUA_LLM_PROVIDER=anthropic` (com *LLM-as-judge*), e os números de tempo/custo passam a refletir o provedor escolhido. As correções aplicadas durante o desenvolvimento (ex.: padrões de AVC e anafilaxia que inicialmente não disparavam) demonstram o valor do eval como rede de proteção contra regressões.

## 5. Guardrails clínicos

- **Red flags** (8 tipos): infarto, AVC, insuficiência respiratória, anafilaxia, sangramento grave, alteração de consciência, crise hipertensiva e ideação suicida. Padrões exigem co-ocorrência quando necessário (ex.: dor no peito + irradiação/sudorese) para reduzir sobretriagem.
- **Escopo e jailbreak**: classificação de intenção e detecção de tentativas de quebra de persona/roleplay.
- **Moderação de saída**: bloqueia diagnóstico definitivo e prescrição autônoma, substituindo por texto seguro.
- **Anonimização (LGPD)**: mascara CPF, e-mail, telefone e IDs em logs.

## 6. Limitações

- A persona e os dados de pacientes são **sintéticos**; o sistema **não é dispositivo médico**.
- O embedding por hashing tem recall limitado — recomendado trocar por `sentence-transformers` em uso real.
- O eval offline não mede qualidade de linguagem natural; isso requer o provider real.
- A base de conhecimento é reduzida (escopo acadêmico) e não substitui fontes clínicas oficiais.

## 7. Roadmap

1. Avaliação com *LLM-as-judge* em escala usando Claude e relatório comparativo entre providers.
2. Memória de longo prazo por beneficiário (histórico conversacional persistente).
3. Observabilidade com tracing (LangSmith) e *dashboards* de taxa de escalada em produção.
4. Integração real com agenda Care Plus e wearables (substituindo os mocks).
5. Expansão da base de conhecimento com protocolos oficiais versionados.

## 8. Como executar

Ver instruções detalhadas no `README.md` (caminho gratuito offline e caminho completo com Claude/Ollama).
