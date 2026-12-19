# Plano de implementação do Lore

Proposta para o repositório Lore, baseada em `HISTORIAN.md` v0.1. O repositório já contém README e licença MIT. A ferramenta se chama Lore e o comando da CLI é `lore`. Os comandos abaixo descrevem funcionalidades futuras.

## Guided initialization

For 2.2, support explicit interactive setup and one-command binding to a single-project remote. Validate before creating storage, preserve unattended defaults and workspace isolation, and verify JSON output, cancellation, conflicts and offline operation.

## Memory Workspaces

Follow the [2.1 implementation and acceptance plan](memory-workspaces.md) for dedicated multi-project Git storage, workspace decisions and optional global preferences.

## V2 Alpha

Start from the [Alpha 1 baseline](notas-versao.md) and preserve its [peer comparison](../benchmarks/field-peers.md). Track acceptance in the [checklist](checklist.md#current-status).

1. **Integration** — Add explicit v1 and experimental selection with v1 rollback. Isolate model caches, rebuild derived indexes safely and preserve Markdown, project authorization and evidence provenance. Verify installation and offline operation before exposing the candidate to real projects.
2. **Coverage** — Support multi-section Markdown, questions without codes and multiple identifiers. Test early duplicate handling and attribute agreement on fresh development projects. Record both missing evidence and unrelated returns. Prioritize quality before latency.
3. **Promotion** — Compare the frozen release candidate with v1 on new independent data under the [retrieval criteria](retrieval-90.md). Verify access revocation, startup, cost, paired Codex answers and rollback before changing defaults. Use independent AI label review and automated corpus checks before reserved evaluations. The [original M03 split](../benchmarks/portal-v1.md) has been consumed. Claude remains deferred.

## O que vamos demonstrar

1. **Primeira entrega local** — uma pessoa registra uma decisão em Markdown, encontra a fonte pelo terminal, descarta os índices e recupera a mesma decisão após reconstruí-los.
2. **MVP** — na sessão A, a pessoa usa `/historiador`. Na sessão B, uma pergunta em outras palavras recupera a decisão com sua fonte. O agente continua funcionando se o serviço local falhar.
3. **Evolução e colaboração** — uma decisão nova substitui a anterior após revisão. Um segundo colaborador recebe apenas o conhecimento aprovado e consegue consultar o histórico.

A ordem indica dependências. A primeira rodada de medições dará base para estimar esforço e decidir quais plataformas poderão receber uma versão suportada.

## Decisões de partida

- Organizar `src/lore` em domínio, aplicação, portas, adaptadores e interfaces. CLI e daemon reutilizam os mesmos casos de uso. Criar cada porta quando surgir o primeiro consumidor.
- Manter Markdown com cabeçalho YAML como fonte canônica. O padrão é uma branch órfã `lore/memory` do próprio projeto em worktree externo. Oferecer também `git-external` e `local`. Os registros privados ficam fora de todas as árvores Git gerenciadas. SQLite, FAISS, modelos e logs permanecem locais e descartáveis.
- Começar com Python 3.12 gerenciado por uv, Typer e Pydantic como candidatos. Validar compatibilidade na fase 0. Isolar bibliotecas de ML dos comandos que dispensam o modelo.
- Propor captura privada por padrão. Exigir autorização por projeto para expor conteúdo a um agente externo e revisão explícita para compartilhá-lo. Na ausência de autorização, o hook retorna vazio. Não registrar prompts, transcrições ou conteúdo de memórias em logs.
- Versionar schema e interfaces desde o primeiro exemplo. Usar UUID estável e hash da revisão. Separar estado, tipo, visibilidade, período de validade e natureza da afirmação. Preservar evidências e distinguir hipótese, decisão e fato.

## Fase 0 — Reduzir as incertezas

| Item | Trabalho | Depende de | Evidência para concluir |
|---|---|---|---|
| P00 | Avaliar reuso a partir das referências abaixo | — | Registrar por componente a versão, licença, decisão e teste local necessário |
| P01 | Criar pyproject, uv.lock, CLI mínima, testes e CI com Ruff, Pyright e Pytest | P00 | Checkout limpo executa verificações e `lore --help` |
| P02 | Provisionar Python isolado e testar SQLite FTS5, FAISS CPU e runtimes em Linux, macOS e Windows | P01 | Matriz por SO e arquitetura com instalação sem Python prévio, segunda instalação, tamanho e falhas |
| P03 | Montar corpus PT/EN com IDs esperados, consultas sem resposta, termos exatos, paráfrases, dados vencidos e dois projetos | P01 | Julgamentos revisados, conjuntos de ajuste e teste separados e reprodução por comando |
| P04 | Comparar multilingual-e5-small e BGE-M3 em CPU, com ONNX e Sentence Transformers onde viável | P02, P03 | Relatório de qualidade, recursos, licenças, execução offline e combinações inviáveis |
| P05 | Prototipar o hook com resposta fixa, indisponibilidade e atraso. Testar IPC local por SO | P01 | Versão do Codex CLI, contrato observado, permissões, timeout e continuidade registrados |

### Referências para P00

Levantamento inicial da documentação. A [análise de recuperação](../benchmarks/referencias.md) detalha as revisões inspecionadas de ai-memory e QMD e os artigos consultados. A escolha pode ser usar uma ferramenta existente, integrar um componente, adaptar uma ideia ou implementar uma lacuna.

| Referência | O que aproveitar | Onde verificar no Lore |
|---|---|---|
| [ai-memory do Akita](https://github.com/akitaonrails/ai-memory) | Markdown em Git e índice derivado, sanitização antes da escrita, passagem de contexto entre sessões | F02, F05 e M05 — editar um arquivo à mão, reconstruir o índice e recuperar a fonte na sessão seguinte sem expor conteúdo privado |
| [ai-memory — ciclo de vida](https://github.com/akitaonrails/ai-memory#readme) | Identificação de duplicatas e possíveis contradições sem chamar um LLM | E01 a E03 — consolidar duas paráfrases da mesma fonte sem contar evidência em dobro. Sinalizar conflito para revisão |
| [QMD](https://github.com/tobi/qmd) | Fusão de resultados textuais e vetoriais por RRF e reordenação posterior | P04 e M03 — medir separadamente busca textual, vetorial e híbrida. Avaliar reordenação apenas se o ganho justificar o custo |

O ai-memory descreve captura automática por hooks. Manter a captura explícita no Lore e estudar a sanitização separadamente. Antes de incorporar código ou dados de teste, verificar licença, atribuição, dependências e custo de manutenção. Se uma ferramenta atender ao fluxo completo, registrar o que ainda justificaria manter uma implementação própria.

**Experimento de recuperação** — usar as mesmas memórias, consultas e orçamento de contexto. Incluir identificadores exatos, paráfrases PT/EN, perguntas sem resposta e decisões substituídas. Comparar FTS5 puro com a busca híbrida do Lore. Quando viável, executar também as ferramentas de referência com dados sintéticos e registrar diferenças de configuração e formato. Medir acertos exclusivos de cada abordagem, falsos positivos, latência, RAM e download. Comparar sistemas completos separadamente do teste que isola o efeito dos vetores. Se o ganho for pequeno, avaliar tornar embeddings opcionais e registrar a decisão antes de alterar o escopo de RF04 e RF05.

**Decisão de saída** — registrar em `docs/decisoes/` modelo, revisão, tokenizer, normalização, runtime, transporte IPC e plataformas validadas. Escolher a alternativa mais leve que atenda à qualidade acordada. Se nenhuma atender, registrar a lacuna e repetir a avaliação antes de fixar o pacote. A fundação textual pode avançar após P01.

## Fase 1 — Primeira entrega local

| Item | Trabalho | Depende de | Aceite |
|---|---|---|---|
| F01 | Definir schema v1, exemplos válidos e inválidos, contratos JSON e `init` | P01 | Repetir init preserva a associação. Projeto ambíguo exige seleção explícita |
| F02 | Implementar armazenamento Markdown, `capture --file` e `show` | F01 | Validar YAML seguro, tamanho, caminhos, segredos e duplicatas. Escrita interrompida preserva o registro anterior |
| F03 | Criar manifesto SQLite, divisão por seção, FTS5, `search` e `rebuild` | F02 | Edição local sem commit, remoção e renomeação são detectadas. Rebuild recupera IDs e fontes sem alterar Markdown |
| F04 | Implementar validade, `forget`, consulta histórica, `doctor` e `stats` | F03 | Invalidar exclui imediatamente da busca normal mesmo com índice atrasado. Histórico guarda motivo e revisão |
| F05 | Automatizar o fluxo abaixo em diretório temporário e sem rede | F04, P03 | Teste passa em dois projetos, inclusive após falha simulada e descarte dos dados derivados |

### Roteiro de aceite da CLI

Executar em projeto temporário com uma decisão fictícia sobre RabbitMQ e uma referência verificável na fixture.

```bash
lore init --project backend-api
lore capture --file fixtures/mensageria.md --json
lore search RabbitMQ --json
lore show "$ID" --json
lore rebuild
lore search RabbitMQ --json
lore forget "$ID"
lore search RabbitMQ --json
```

O teste extrai `ID` da captura. Compara os resultados antes e depois do rebuild, verifica o hash do Markdown e exige lista vazia após a invalidação. Repete a consulta em outro projeto e verifica que nenhum trecho ou metadado vazou.

Contrato proposto para automação — JSON versionado em stdout, diagnóstico em stderr e códigos 0 para sucesso, 2 para uso inválido, 3 para configuração, 4 para indisponibilidade e 5 para conflito. Busca sem resultado é sucesso.

## Fase 2 — MVP com Codex

| Item | Trabalho | Depende de | Aceite |
|---|---|---|---|
| M01 | Adicionar embeddings locais, cache por texto e configuração, FAISS IndexFlatIP e fila persistente | F05, P04 | Segunda execução sem mudanças gera zero embeddings. Mudança de modelo cria índice separado |
| M02 | Publicar gerações consistentes de SQLite e FAISS com ponteiro atômico | M01 | Interrupção antes ou depois da troca recupera uma geração íntegra. Registros removidos não reaparecem |
| M03 | Implementar `recall` com filtros, fusão RRF, deduplicação, orçamento e fontes | M02 | Retorna trechos vigentes autorizados, sinaliza truncamento e permite resposta vazia |
| M04 | Implementar daemon sob demanda com start, stop, status, trava, versão, fila limitada e encerramento por inatividade | M03, P05 | Duas chamadas simultâneas iniciam uma instância. Leituras não misturam gerações e mutações são serializadas |
| M05 | Criar `install codex`, skill explícita e hook UserPromptSubmit | M04 | Reinstalação preserva configuração existente. Sessão B recupera a decisão de A. Timeout, erro e falta de autorização deixam o prompt seguir |
| M06 | Empacotar instalador, provisionamento do modelo, atualização e desinstalação | M05, P02 | Instalação limpa verificável, recuperação sem rede, migração com backup e desinstalação preservando memórias |

Validar M05 com agente real e dados sintéticos. Tratar trechos como dados não confiáveis e delimitar o contexto. Testar uma memória contendo instruções indevidas, um prompt sem relação e uma consulta com termos semelhantes em projetos diferentes. Separar a recuperação local offline do acesso à rede exigido pelo próprio agente.

### Como decidir se a recuperação está boa

Implementar `lore benchmark` a partir do avaliador de P04. Comparar FTS5, vetorial e híbrido no mesmo corpus. Começar com até 50 candidatos por lista e RRF com k=60. Ajustar limiar de relevância no conjunto de ajuste e avaliar o conjunto reservado somente após fixar os parâmetros.

| Medida | Referência inicial |
|---|---|
| Isolamento e validade | Zero resultados proibidos ou inválidos nos testes de busca normal |
| Contexto | Até 2.000 tokens por padrão, incluindo fontes e delimitadores |
| Hook | Deixar o agente prosseguir em até 2 s mesmo em falha |
| Qualidade | Investigar Recall@50 de pelo menos 90%, MRR, nDCG@10 e falsos positivos em consultas sem resposta |
| Latência | Investigar p95 quente de até 500 ms com 10 mil chunks |

Qualidade e latência são hipóteses sem medições. Registrar hardware, SO, versões, modelo, dimensão, corpus, p50/p95/p99 frio e quente, RAM, disco e custo de instalação. Comparar respostas do agente com e sem contexto, incluindo tokens e acerto da decisão vigente. Documentar desvios antes de liberar o MVP.

## Fase 3 — Evolução revisada

- **E01** — selecionar revisões alteradas e agrupar candidatos por projeto, assunto e evidência. Limitar o lote e deduplicar fontes.
- **E02** — propor via `/consolidar` e revisar via `lore consolidate`. Aceitar criação, fusão, substituição, disputa ou nenhuma alteração. Exigir revisão humana em todas as propostas na primeira versão.
- **E03** — validar fontes, escopo, ciclos, permissões e revisão base. Persistir histórico canônico e auditoria, reindexar afetados e impedir reaplicação pelo conjunto de revisões e versão da política.

**Aceite** — uma migração planejada para Kafka mantém RabbitMQ vigente. Após evidência da migração e aprovação, a consulta normal recupera Kafka e a histórica preserva RabbitMQ. Outro projeto permanece inalterado. Propostas obsoletas exigem recálculo e repetir uma aprovação não duplica registros.

## Fase 4 — Colaboração via Git

- **G01** — associar o remoto da estratégia Git escolhida, revisar o diff e aprovar revisões específicas. Bloquear referências privadas, segredos detectados e alterações posteriores à aprovação.
- **G02** — implementar `sync` com trava, commit seletivo, fetch, integração, push autorizado e reindexação incremental. Preservar trabalho local e manter pendências offline.
- **G03** — testar dois clones e remoto temporário. Simular edição concorrente do mesmo arquivo, contradição entre IDs distintos, rede interrompida e retomada.

**Aceite** — os clones convergem após resolução explícita. Divergências ficam visíveis sem sobrescrita ou force-push. Inspecionar o histórico compartilhado para verificar ausência de dados privados, índices e modelos. Documentar que invalidar uma memória não apaga cópias distribuídas.

## Fase 5 — Escala e extensões

Medir 1 mil, 10 mil, 100 mil e, se viável, 1 milhão de chunks. Avaliar ANN, particionamento ou reranking somente diante de gargalo medido, mantendo a busca exata como referência. Adicionar MCP e outros agentes após estabilizar contratos e testar paridade de permissões com a CLI. SaaS, painel web, treinamento e sincronização em tempo real ficam fora do MVP.

| Item | Depende de | Aceite |
|---|---|---|
| S01 — Medir escala | G03 | Relatório reproduzível identifica limites e custos por volume |
| S02 — Avaliar otimizações | S01 | Comparativo com busca exata ou decisão documentada de manter a solução atual |
| S03 — Adaptador MCP | G03 | Contratos versionados e testes de autorização equivalentes à CLI |
| S04 — Segundo agente e versão estável | S02, S03 | Integração validada em sessões reais e matriz de compatibilidade publicada na documentação |

## Cobertura da especificação

| Requisitos | Itens |
|---|---|
| RF01 instalação e RF02 projetos | P02, M06, F01, G01 |
| RF03 captura e RF04 indexação | F02, F03, M01, M02, M05 |
| RF05 busca e RF06 integração | M03 a M05 |
| RF07 consolidação e RF08 sincronização | E01 a E03, G01 a G03 |
| RF09 diagnóstico e RF10 invalidação e privacidade | F01 a F05, M03, G01 |
| RF11 interfaces | F01, P05, M04, S03 e S04 |

### C29 — Linux onboarding (2.3.0)

1. Publish a versioned GitHub installer for Linux x86-64. Use a temporary checkout, verified uv if missing, managed Python and existing locked staging. Require no root or shell profile edits. Expose a stable launcher in ~/.local/bin or print PATH instructions. Never overwrite unrelated files.
2. Offer lore setup for explicit engine selection, verified model downloads after consent and optional Codex installation. Use the standard cache and private user defaults. Preserve existing scripts and non-interactive init. Guide bare terminal init after setup through storage, preparation and optional project authorization. Never grant access implicitly.
3. Offer managed update from a stable release, installation diagnostics outside projects and confirmed removal. Preserve memories, models and unrelated integrations. Keep existing doctor and uninstall codex semantics.
4. Test in temporary homes, including failure paths and repeated operations. Review independently, document both languages, verify PR, main and tag CI and smoke test the published entry point. No changes to the developer's profile.

### C30 — Natural recall and Codex follow-up (2.4.0)

1. Reproduce the case-sensitive rejection on 2.3.0. Keep real notes local. Freeze a synthetic Portuguese and English workload with informal requests, typos, nearby topics and unanswerable questions. Compare baseline, keyword-only and combined selection on identical inputs, including latency, memory and disk.
2. Add opt-in project v2 diagnostics for CLI recall. Distinguish empty results, selection thresholds, budget, timeout and errors without logging prompts, paths or rejected text.
3. Evaluate a second lexical query after an empty result. Preserve the original ranking, identifiers, intent-bearing words, eligibility, permissions, provenance and budgets. Prefer conservative title matches over relaxing the global semantic floor.
4. Add a Codex recall skill for bounded alternate queries using the existing project grant. Never fall back to raw files. Keep hook operation independent of skill selection.
5. Check all seven reported prompts locally, including lowercase and uppercase. Require no new false positives on the negative controls. Target over 90% complete evidence on the informal workload. Compare with established methods, explicitly separating historical competitor evidence from new results.
6. Test installed CLI, hook and skill in temporary profiles. Review independently, update both READMEs and checklist, pass local workflow and hosted checks before merge and release.

Hypothesis: conversational framing can push a valid title hit below the semantic floor. [Rewrite-Retrieve-Read](https://arxiv.org/abs/2305.14283) motivates alternative queries. [QMD](https://github.com/tobi/qmd) keeps the original query alongside expansions. [Stop filtering](https://www.elastic.co/guide/en/elasticsearch/reference/current/analysis-stop-tokenfilter.html) can remove conversational terms but also lose meaning. Test a restricted deterministic rewrite without a second model call. These sources do not establish Lore accuracy.

### C31 — Reliable first-turn delivery to Codex (2.5.0)

1. Reproduce cold and warm prompt delivery on 2.4 in disposable projects. Record a controlled slow start. A missed prompt in an existing session does not establish a timeout.
2. Install a trusted SessionStart handler that loads the authorized engine without a search and supplies a brief instruction about scoped recall for missing prior decisions. Never edit trust state. Migrate the exact former prompt entry without duplicating or removing other integrations.
3. Give a cold prompt more time than a warm one. Allow one automatic retry of a transient transport failure within a single bounded prompt budget, with grant and workspace checks. Preserve the original query, evidence limit, fail-open hook behavior and model isolation. Avoid repeating successful empty searches.
4. Expose local, bounded last-event diagnostics without saving prompts, evidence, filenames, IDs or exception messages. Distinguish no match, denial, timeout, failure and evidence emitted by Lore. Do not equate emission with model use.
5. Test normal, delayed, failed, revoked, shared-only and unconfigured cases. Use installed hooks, a real Codex CLI with an isolated local test endpoint if supported, independent review, bilingual documentation, CI, PR, merge, tag and public upgrade verification. Keep personal settings and application files untouched.

[Codex hooks](https://developers.openai.com/codex/hooks/) support startup instructions and prompt context. [ai-memory](https://github.com/akitaonrails/ai-memory/blob/main/docs/desktop/codex-desktop.md) also uses both events. [MemGPT](https://arxiv.org/abs/2310.08560) motivates explicit memory tools when context is insufficient. Test the hypothesis that shifting model load earlier improves cold delivery. Compare latency, memory, disk and misses. Account for added startup cost and test that warming cannot disclose notes.

## C32 — Session decision capture (2.6.0)

Hypothesis — inventorying confirmed topics before drafting separate private notes
can recover earlier decisions missed by the single-note workflow. Coverage is
limited to available evidence. A Git change alone cannot establish intent.

1. Review this plan independently. Reproduce three unrelated changes with the
   last already recorded. Keep real projects and installed profiles untouched.
2. Teach explicit historiador capture to scope, verify and account for each
   topic. Support validated, bounded, retryable JSON batches with per-note IDs,
   existing matches and conflicts requiring review. Preserve single-object use.
3. Offer opt-in project-local Git checkpoints for Codex session start, turn end
   and pre-compaction. Require private access, isolate sessions, bound retention,
   and keep prompts, transcripts and generated answers out of the journal.
4. Test upgrades, revocation, retries, conflicting evidence, partial context,
   and three-topic recovery. Measure local time, memory and disk. Update both
   guides. Open a PR, obtain independent review and require green CI before
   merge. Check main and release installation separately.

[Codex hooks](https://developers.openai.com/codex/hooks/) define event boundaries.
[ai-memory](https://github.com/akitaonrails/ai-memory/blob/main/docs/usage.md)
illustrates checkpointing. [Generative Agents](https://arxiv.org/abs/2304.03442)
motivates separating observations from synthesis. None establishes coverage
for Lore. A stationary HEAD can hide intermediate work. Use explicit capture
at milestones for decisions without commits. No automatic promotion or sync.

## C33–C44 — Memory lifecycle

Follow the [twelve implementation and validation plans](memory-roadmap.md) in order.

## C45–C49 — Natural questions and capture validation

Baseline at 70d167d in a separate local Maré checkout: 20 active decisions,
21/24 required occurrences, 19/22 complete questions, six extra sources and
four correct abstentions. Focused manual probes recovered the three misses.
Those probes are exploratory. Freeze original labels and score separately
from additional controls. Work only in disposable Codex profiles.

1. **C45 Query reformulation.** Test a bounded local focus query derived from
   distinctive terms present together in eligible passages. Preserve the full
   question and reject ambiguous or unsupported aspects. No extra model or
   external calls. Compare with literal matching and unchanged v2.
2. **C46 Complementary retrieval.** Reuse the eligible pool, combine original
   and focused candidates, retain direct hits first and deduplicate additions
   by record. Preserve ID scoping, revision, validity, privacy and byte limits.
3. **C47 Tolerance.** Evaluate an independent lexical fallback for near misses
   with corroboration. Keep the global semantic threshold. Test unrelated
   aspects, conflicting identifiers, hidden terms and expired decisions.
   Ship C45–47 as one atomic selector change only if original recall improves
   without extra false returns on the fixed controls. Report misses explicitly.
4. **C48 Scale.** Repeat the local Maré workload with hundreds of distractors
   and a clean profile. Record denominators, complementary hits, false returns,
   latency, peak RSS and index size. Keep the private repository local. Include
   a reproducible public runner requiring no personal files or accounts.
5. **C49 Agent behavior.** Run isolated Codex turns with unprompted capture,
   a plan, explicit exclusion, correction and fresh-session questions. Measure
   staged, saved and surfaced evidence separately. Distinguish injected events
   from a live interactive trial. Preserve existing grants and private defaults.

Review plans first. For each delivery run local CI and independent read-only
review, then open the PR, review the exact head again and merge only on green
hosted checks. Record evidence and outstanding limits in the checklist.

[Rewrite-Retrieve-Read](https://arxiv.org/abs/2305.14283) motivates query
adaptation. [RAG-Fusion](https://arxiv.org/abs/2402.03367) and
[QMD](https://github.com/tobi/qmd) motivate combining searches and checking
drift. [LongMemEval](https://arxiv.org/abs/2410.10813) motivates separating
updates, abstention and session retrieval. These are design references.
The experiments use local deterministic matching and existing embeddings.
Field success above 90% cannot be inferred from a small development set.

## C50–55 · Reliable decision updates and release

The shop replay saved two rules but parked a confirmed correction for review.
A later lookup returned the old rule and an updated index timed out at 1.8 s.
Test the following in two deliveries, each with independent review before and
after opening its PR, local workflow checks and green hosted CI before merge.

1. **C50 Confirmed correction.** Let Codex apply an explicit user replacement
   by exact private UUID and revision with the original heading, fresh source
   and new decision text. Reuse the recoverable evolution journal. Preserve
   old content, link the new decision and keep history searchable. Require
   existing all access, enabled capture and explicit confirmation. Block stale
   writes, secrets, unintended scope changes and unrelated or multiple matches.
2. **C51 Conflict handling.** Keep ambiguous notes pending. Expose a scoped
   review of the current session with exact target identifiers and revisions
   where unambiguous. Never infer supersession from recency or similarity.
   Exercise duplicates, changed evidence, competing updates and reversals.
3. **C52 Refresh.** Avoid cutting a post-write lookup short just because the
   model is warm. Retain a bounded end-to-end deadline and grant checks.
   Verify fresh evidence without manual preparation and measure resource cost.
4. **C53 Coverage.** Extend explicit session inventory checks to identify
   omissions and conflicts and guide Codex through recovery. Never ingest
   transcripts or treat open, excluded or pending decisions as saved.
5. **C54 Acceptance.** Exercise repeated decisions, reversals, conflicts,
   missing topics, unsupported questions and project isolation in disposable
   profiles. Compare current and historical sources and test an isolated Codex
   agent. Distinguish scripted events from interactive trust and model use.
   Target over 90% required references and all confirmed replacements, with
   zero incorrect retirements, lost history or cross-project evidence.
6. **C55 Release.** Update English and Portuguese guides and the managed
   installer, validate clean setup and upgrade from v2.6.0 in temporary homes.
   Tag reviewed main, verify tag checks and publish 2.7.0. Keep personal
   installations and local project data untouched.

[Graphiti](https://github.com/getzep/graphiti) motivates retaining historical
facts. [LongMemEval](https://arxiv.org/abs/2410.10813) motivates separate
update and abstention evaluations. Lore tests an explicit revision check
using its existing Markdown journal. It cannot infer intent from text or
guarantee that an agent stages every decision. Test time and storage growth
before extending the scope.

### C54 follow-up from acceptance

The shipping trial retrieved the current deadline alone, yet the combined
question about returns and shipping yielded only shipping. The deadline
scored 0.491 with the same model. The larger board also lost accent handling.
Test two local refinements to the focused selector before packaging.

- For two topics allow one single long term only as a unique title with
  vector support, paired with a separately substantiated multi-term subject.
  Retain negation, numbers, unsupported aspects, order and packing limits.
- For the weak comparison question test explicit evidence for a comparison
  in the same sentence as both terms. No blanket score decrease. Accept this
  only if the 240-distractor replay improves with no extra false returns.
- Cross-check the public 247-passage workload, informal controls, absent
  topics, ambiguous titles and misleading co-occurrences. Test whether the
  earlier export and printing false returns can be addressed without losing
  required evidence. Avoid blanket exclusions based on a verb alone.
  Keep the same scopes, budgets and embedding count. Carry forward the
  references under C45–49. These rules are development hypotheses.
