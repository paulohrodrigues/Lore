# Lore — Checklist de execução

[Voltar ao plano e aos critérios de aceite](plano-implementacao.md)

## Como trabalhar por partes

Aplicar o [fluxo de validação e revisão independente](../AGENTS.md) em cada entrega.

1. Começar pelo primeiro item aberto cujas dependências estejam atendidas. Seguir a ordem abaixo por padrão. Começar pela avaliação de reuso em P00.
2. Marcar cada passo com `[x]` após verificar o resultado. Ao terminar um item, registrar a evidência junto dele e conferir o aceite no plano. Um passo condicional dispensado exige justificativa.
3. No fim de cada sessão, atualizar a retomada abaixo. Em caso de bloqueio, registrar a causa e quais itens independentes podem avançar.
4. Fechar o check-in da fase só após revisar os resultados. Registrar desvios, decisões e o próximo item. Os check-ins são revisões de progresso e não geram commits automáticos.

## Current status

- **Release target** — 2.7.0 for Linux x86-64 with Codex. The package, installer and both guides include C33–55. Use the [published releases](https://github.com/paulohrodrigues/Lore/releases) to confirm availability.
- **Prior baseline** — 2.6.0. Its installer predates the session review and focused retrieval changes.

## Índice

- [Fase 0 — Viabilidade](#fase-0)
- [Fase 1 — CLI local](#fase-1)
- [Fase 2 — MVP com Codex](#fase-2)
- [Fase 3 — Evolução da memória](#fase-3)
- [Fase 4 — Colaboração](#fase-4)
- [Fase 5 — Escala e extensões](#fase-5)
- [Phase 6 — Complete evidence above 90%](#phase-6)

## Fase 0

**Viabilidade**

### P00

**Avaliação de reuso**

- [x] Mapear referências e relacioná-las aos critérios de aceite do Lore.
- [x] Fixar revisões, conferir licenças e inspecionar código e testes de captura, busca e consolidação.
- [x] Registrar por componente o que usar diretamente, adaptar ou implementar e quais lacunas exigem experimentos em P03 e P04.

**Evidência** — [levantamento documental](plano-implementacao.md#referências-para-p00). [Inspeção de código e testes](reuso.md) aprovada pelo revisor independente. Suítes externas não executadas.

### P01

**Estrutura inicial**

- [x] Criar pyproject.toml, src/lore e o comando lore com ajuda e versão.
- [x] Fixar dependências em uv.lock e configurar Pytest, Ruff e Pyright.
- [x] Testar a CLI instalada em ambiente limpo e reproduzir localmente as verificações configuradas na CI.

**Evidência** — P01 aprovado após revisão independente e nova verificação da licença na wheel. Em cópia limpa, os [comandos da CI](../.github/workflows/ci.yml) passaram com instalação não editável, Ruff, Pyright e [4 testes](../tests/test_cli.py). Validado também com `uv build --wheel`. Execução remota aprovada na matriz de P02.

### P02

**Instalação experimental**

- [x] Validar Linux sem Python prévio, incluindo reinstalação offline.
- [x] Configurar matriz de CI com Python gerenciado e cache temporário.
- [x] Executar em macOS ARM64 e Windows x64 e confirmar independência do Python do sistema.
- [x] Provisionar uv e Python isolado, testar FTS5, FAISS CPU e runtimes.
- [x] Reinstalar e registrar SO, arquitetura, downloads, tempo e incompatibilidades.

**Evidência** — [relatório e reprodução](instalacao-experimental.md). A implementação e o teste Linux foram aprovados em revisão independente. O revisor mediu 11 s na instalação fria e menos de 1 s na reinstalação. A revisão independente confirmou a matriz multiplataforma em [48904128975](https://github.com/paulohrodrigues/Lore/actions/runs/48904128975).

### P03

**Corpus de avaliação**

- [x] Criar dois projetos fictícios com decisões vigentes, vencidas e conflitantes.
- [x] Escrever consultas PT/EN exatas, vagas, por paráfrase e sem resposta.
- [x] Conferir IDs e separar ajuste e teste em arquivos de avaliação reproduzíveis.
- [x] Ampliar a amostra com distratores e registrar a versão synthetic-v2.
- [x] Freeze the corpus and independently audit labels with AI and automated checks.

**Evidência** — [Corpus synthetic-v2](../benchmarks/README.md) com 132 memórias e 48 consultas. O revisor independente aprovou os rótulos após correção da pergunta ambígua sobre os convites. See the [independent AI label audit](../benchmarks/portal-v1.md). Executar `uv run --locked pytest -q tests/test_corpus.py`.

### P04

**Modelos locais**

- [x] Medir [cobertura de múltiplas fontes](../benchmarks/cobertura.md) até 2.111 memórias. Revisão independente aprovada nas 72 combinações, com reprodução offline do MiniLM e recálculo das métricas do BGE. BGE-M3 por partes cobriu 10 de 12 perguntas com três posições. Distratores sintéticos, sem avaliação de respostas. Próximo passo é testar expansão seletiva do contexto. Linux local com Ruff, Pyright, 74 testes regulares, um offline, CLI e instalação dupla. CI remota acompanhada no PR.
- [x] Medir FTS5 como referência no conjunto de ajuste.
- [x] Comparar E5 e BGE-M3 nos runtimes viáveis, incluindo execução offline.
- [x] Registrar qualidade, memória, latência, tamanho e licença e justificar a seleção provisória.
- [x] Comparar filtros de abstenção em 12 pares novos de desenvolvimento.
- [x] Medir reordenação dos cinco primeiros candidatos e simular a cascata de recuperação.
- [x] Testar [expansão seletiva](../benchmarks/cobertura.md#expansão-seletiva-do-contexto) e fusão textual. Revisão independente aprovou a reprodução offline e as 72 combinações. BGE-M3 manteve 10 de 12 consultas completas com 63 posições contra 36 da referência curta. Não promover a regra. Próximo passo é comparar perguntas naturais e avaliar respostas. Linux local com Ruff, Pyright, 83 testes, um offline, CLI e instalação dupla. CI remota acompanhada no PR.
- [x] Avaliar [perguntas naturais com Codex](../benchmarks/respostas.md). Revisão independente aprovou os 24 prompts e respostas. Três notas deram 2 de 6 completas e dez deram 5 de 6. Duas negativas sintéticas, uma execução por condição. Próximo passo é investigar a fonte a14 ausente e ampliar as negativas. Linux local com Ruff, Pyright, 85 testes, um offline, CLI e instalação dupla. CI remota no PR sem geração externa.
- [x] Avaliar [busca complementar com Codex](../benchmarks/respostas.md#busca-complementar-com-codex). Revisão independente aprovou os 18 rankings e respostas. A intercalação recuperou 8 de 8 fontes em quatro pedidos selecionados retrospectivamente. Validar em perguntas novas e testar o acionamento automático. Linux local com Ruff, Pyright, 88 testes, um offline, CLI e instalação dupla. CI remota acompanhada no PR.
- [x] Medir [acionamento de busca pelo Codex](../benchmarks/decisao.md). Revisão independente aprovou 20 respostas e reproduziu dez rankings textuais. A decisão usaria 15 chamadas em vez de 20 com busca obrigatória. Nenhum complemento melhorou a cobertura. Próximo passo é investigar a1 e testar pedidos recuperáveis na segunda etapa. Linux local com Ruff, Pyright, 91 testes, um offline, CLI e instalação dupla. CI remota acompanhada no PR.
- [x] Testar [diversificação da busca complementar](../benchmarks/diversidade.md). Revisão independente reproduziu 16 rankings por método e conferiu sete respostas. Pares com raridade recuperaram 18 de 18 fontes, uma a mais que a referência. Validar com perguntas inéditas e termos raros irrelevantes. Linux local com Ruff, Pyright, 94 testes, um offline, CLI e instalação dupla. CI remota acompanhada no PR.
- [x] Medir [robustez a identificadores exclusivos](../benchmarks/robustez.md). Reprodução independente aprovada nos sete cenários e 35 combinações. A raridade manteve 24 fontes em sete vagas por pedido, mas perdeu uma em três vagas. Próximo passo é testar o tratamento de códigos explícitos e incidentais. Linux local com Ruff, Pyright, 97 testes, um offline, CLI e instalação dupla. CI remota acompanhada no PR.
- [x] Comparar [códigos explícitos e incidentais](../benchmarks/codigos.md). Revisão independente reproduziu cinco cenários, conferiu 16 pedidos e quatro respostas. Busca exata cobriu 10 de 10 positivas em até duas posições. Duas negativas com texto adicional receberam sugestões. Avaliar ambiguidades antes de promover. Linux local com Ruff, Pyright, 102 testes, um offline, CLI e instalação dupla. CI remota acompanhada no PR.
- [x] Avaliar [códigos ambíguos](../benchmarks/ambiguidade.md). Revisão independente reproduziu os 16 rankings e conferiu nove respostas. Primeiro resultado pertinente em 12 de 14 pedidos, com uma negação não reconhecida. Avaliar pedidos com partes independentes. Linux local com Ruff, Pyright, 105 testes, um offline, CLI e instalação dupla. CI remota acompanhada no PR.
- [ ] Retomar a comparação com Claude em etapa futura.
- [x] Validar a abstenção e congelar os parâmetros antes de avaliar o teste reservado.

**Política v1** — [BGE-M3 FP32, corte 0,52 e RRF](../benchmarks/politica.md). Revisão independente aprovada com reprodução dos hashes e 500 casos de fusão. Retorno em 11/12 negativas difíceis. O reservado segue fechado. Localmente passaram 107 testes, roteiro offline, Ruff, Pyright e instalação em Linux. CI remota aprovada no [PR #15](https://github.com/paulohrodrigues/Lore/pull/15).

**Evidência** — [Referência textual](../benchmarks/README.md) reproduzida e aprovada em revisão independente. Executar `uv run --locked --offline python -m benchmarks.fts5`. A fonte correta apareceu em primeiro lugar em 9 das 18 consultas com resposta. Nenhum falso positivo nas seis negativas. Apenas dev foi avaliado. A [comparação offline](../benchmarks/comparacao.md) foi aprovada em revisão independente com reprodução de MiniLM FP32. RRF atingiu 16/18 com 6/6 falsos positivos. Validação local Linux com Ruff, Pyright, 69 testes, um teste offline com AF_UNIX, CLI e instalação dupla. A CI remota é verificada no PR e não executa os modelos.

**Abstenção em dev** — [Experimento pareado](../benchmarks/comparacao.md#abstenção-em-perguntas-pareadas) aprovado em revisão independente com reprodução de MiniLM UINT8 offline. O filtro de cosseno acertou 10 de 12 positivas e sugeriu fontes em 2 de 12 negativas. Antes de fixar um limiar, avaliar suporte ao detalhe solicitado e revisar os rótulos. Validação local Linux com Ruff, Pyright, 71 testes regulares, um offline com AF_UNIX, CLI e instalação dupla. A CI remota é acompanhada no PR.

**Reordenação em dev** — [Resultados](../benchmarks/comparacao.md#resultado-da-reordenação) aprovados após revisão independente dos hashes e recálculo das previsões. A cascata simulada recuperou um acerto e acrescentou cinco falsos positivos. Manter MiniLM UINT8 como referência e testar suporte textual ao detalhe solicitado. Validação local Linux com Ruff, Pyright, 74 testes regulares, um offline, CLI e instalação dupla. Modelos offline somente em execução local. CI remota acompanhada no PR.

### P05

- [x] Conferir contrato do Codex CLI e testar resposta fixa.
- [x] Testar IPC restrito ao usuário no Linux, plataforma do primeiro daemon.
- [x] Simular atraso e indisponibilidade e confirmar que o prompt prossegue.

**Evidência** — [Três sessões sintéticas](decisoes/c0.md) e cinco testes locais do hook aprovados em revisão independente. CI remota aprovada no [PR #16](https://github.com/paulohrodrigues/Lore/pull/16). IPC no macOS e no Windows aguarda adaptação específica.

### Check-in C0

- [x] Registrar decisões sobre runtime, modelo, IPC e plataformas. Identificar opções descartadas e pendências antes de iniciar o MVP.

**Resultado e próximo passo** — [Decisão técnica](decisoes/c0.md) aprovada para Linux com Codex. M01 pode avançar com a referência local. A distribuição depende da avaliação de qualidade.

## Fase 1

**CLI local**

### F01

**Projeto e contratos**

- [x] Definir schema v1 com exemplos dos cinco tipos, estados, autoria, datas, fontes e revisões.
- [x] Criar lore init com associação idempotente e diretórios privados por projeto.
- [x] Testar projetos divergentes, opções globais, JSON, stderr e códigos de saída.

**Evidência** — [Opções globais](../tests/test_cli.py) aprovadas em revisão independente. A CLI preservou o JSON e omitiu a consulta nos diagnósticos. O revisor confirmou que uma chamada Git simulada foi interrompida com código 4 em 1.003 ms com limite de 1 s. Schema v1 aprovado com 24 testes, incluindo quatro regressões da revisão independente. [Testes de inicialização](../tests/test_init.py) e execução em lore-cobaia. O revisor independente aprovou `lore init` após correções de referência simbólica, histórico misturado e repetição fora do Git. Em instalação limpa, `uv run --locked --no-editable pytest -q` passou nos 14 testes. Os hashes dos arquivos e do índice da main permaneceram iguais. Sem sincronização remota.

### F02

**Captura e leitura**

- [x] Validar YAML, tamanho, identidade, visibilidade, duplicatas e caminhos incluindo links simbólicos.
- [x] Detectar segredos e testar que recusas não expõem conteúdo nos logs.
- [x] Implementar capture e show com gravação atômica e simular interrupção.

**Evidência** — [Testes de captura e leitura](../tests/test_records.py) aprovados por revisão independente em cópia limpa. Os 43 testes da suíte passaram com `uv run --locked --no-editable pytest -q`. A revisão confirmou as correções para UUIDs privados compactos e falha ao remover o temporário após publicação. No lore-cobaia, captura e leitura devolveram a mesma revisão da decisão sintética privada, preservando o índice e os arquivos de trabalho.

### F03

**Busca textual**

- [x] Dividir Markdown por seção e registrar hashes e IDs dos trechos no SQLite.
- [x] Atualizar FTS5 para inclusões, edições, remoções e renomeações locais.
- [x] Comparar search antes e depois de rebuild e conferir hashes dos originais.

**Evidência** — [Testes do índice](../tests/test_index.py) e revisão independente aprovados após corrigir a validação de UUIDs privados em arquivos renomeados. A suíte completa passou em cópia limpa com 49 testes. Reproduzir com `uv sync --locked --no-editable --reinstall-package lore` e `uv run --locked --no-editable pytest -q`. Em lore-cobaia, `lore search "fila pedidos" --json` retornou o mesmo resultado antes e depois de `lore rebuild`. Nenhum hash do Markdown, do índice Git ou dos arquivos de trabalho mudou. O índice lê todos os arquivos para conferir hashes e reindexa apenas trechos alterados.

### F04

**Ciclo de vida**

- [x] Filtrar por projeto, permissão, estado e validade com relógio controlado.
- [x] Testar forget com índice atrasado e consulta histórica autorizada com motivo.
- [x] Testar doctor e stats com índice ausente ou corrompido e sem dados sensíveis.

**Evidência** — [Ciclo de vida](../tests/test_lifecycle.py) e [diagnósticos](../tests/test_diagnostics.py) aprovados em revisões independentes. A suíte completa passou com 58 testes. Reproduzir com `uv sync --locked --no-editable --reinstall-package lore` e `uv run --locked --no-editable pytest -q`. Invalidação validada nos limites do cabeçalho e do arquivo. Os diagnósticos detectaram trechos desconectados e estados divergentes do Markdown. A busca recusou resultado invalidado mesmo com o estado alterado diretamente no SQLite.

### F05

**Teste de ponta a ponta**

- [x] Automatizar o roteiro do plano em diretório temporário sem rede.
- [x] Repetir após falha de escrita e descarte completo dos índices.
- [x] Verificar isolamento entre projetos e registrar o resultado reproduzível.

**Evidência** — [Teste F05](../tests/test_offline.py) aprovado em duas execuções Linux com sockets IP bloqueados e instalação não editável. A revisão independente em cópia limpa levou 12,66 s. [Comando de reprodução](../README.md#offline-end-to-end-test). A [CI 49047934669](https://github.com/paulohrodrigues/Lore/actions/runs/49047934669) confirmou o teste em namespace de rede isolado no Linux.

### Check-in C1

- [x] Demonstrar captura, busca, reconstrução e invalidação pelo terminal sem perder a fonte ou expor dados de outro projeto.

**Resultado e próximo passo** — C1 aprovado em revisão independente. Dois repositórios com nome e UUID iguais preservaram isolamento, fontes, estado da main e hashes do Markdown. A falha simulada na publicação permitiu nova captura. A suíte local final passou com 59 testes mais o roteiro isolado. A matriz nativa em Windows e macOS verifica instalação e bibliotecas, enquanto o roteiro completo foi validado em Linux. O check-in C0 segue aberto para o corpus, os modelos e a integração com o agente antes da fase 2.

## Fase 2

**MVP com Codex**

### M01

**Índice vetorial**

- [x] Implementar provedor local, normalização e FAISS exato por projeto e modelo.
- [x] Persistir fila e cache por texto, versão do chunker, modelo e parâmetros.
- [x] Testar repetição sem recomputação, edição de um trecho e troca de modelo.

**Evidência** — BGE FP32 e MiniLM UINT8 offline em CPU calcularam dois vetores, zero ao repetir e um ao editar um texto. MiniLM usa inferência unitária porque a quantização dinâmica variou com o lote. A primeira revisão encontrou reaproveitamento após troca de arquivos entre modelos. A revisão independente aprovou a correção que inclui projeto, modelo e configuração no digest de cada tarefa. A fila retomou só os itens pendentes. Executar `uv run --locked --group native pytest -q tests/test_vectors.py`. Validação local em Linux com 115 testes, roteiro offline, instalação, Ruff e Pyright. CI remota aprovada no [PR #17](https://github.com/paulohrodrigues/Lore/pull/17). Integração com Markdown em M02.

### M02

**Consistência**

- [x] Gerar snapshots com manifesto, hashes e ponteiro atômico.
- [x] Interromper antes e depois da publicação e reconciliar na inicialização.
- [x] Testar exclusão durante recuperação e reconstrução após corrupção.

**Evidência** — Nove testes em `tests/test_snapshot.py` com FAISS e provedor sintético. A primeira revisão reproduziu alteração de leitura por WAL residual. A versão aprovada lê SQLite imutável e reconstrói gerações com auxiliares inesperados. Os vetores são armazenados em float32 e carregados em IndexFlatIP. A troca atômica cobre interrupção de processo. Não simulamos perda de energia. Localmente passaram 124 testes, roteiro offline, instalação, Ruff e Pyright. CI remota aprovada no [PR #18](https://github.com/paulohrodrigues/Lore/pull/18).

### M03

**Recuperação híbrida**

- [x] Implementar recall com filtros de acesso, RRF, deduplicação, fontes e limite de tokens.
- [x] Calibrar top-k e resposta vazia no conjunto de ajuste e congelar parâmetros.
- [x] Run the frozen benchmark on the original reserved split and compare with the plan.

**Evidência** — [Implementação e avaliação em desenvolvimento](../benchmarks/politica.md) aprovadas em revisão independente. A fusão encontrou 18/18 fontes. O contexto com limite conservador entregou 17/18 e houve 2/6 falsos positivos. O revisor confirmou a vigência e o filtro de compartilhamento diante de 59 registros privados mais bem pontuados. Localmente passaram 126 testes, roteiro offline, instalação, Ruff e Pyright. CI remota aprovada no [PR #19](https://github.com/paulohrodrigues/Lore/pull/19). See the [reserved results](../benchmarks/portal-v1.md). O daemon pode usar o contrato já validado.

### M04

**Daemon**

- [x] Implementar start, stop, status, inicialização sob demanda e encerramento por inatividade.
- [x] Validar identidade local, versão, tamanho das mensagens, fila e prazos.
- [x] Testar partida simultânea, leituras concorrentes, escrita serializada e reinício.

**Evidência** — A revisão independente aprovou o daemon Linux após corrigir a versão booleana e fixar o caminho do modelo na partida. Duas consultas simultâneas com BGE offline produziram respostas idênticas no mesmo processo. A fila do socket é limitada e o atendimento é serial. O prazo limita a espera do cliente e uma inferência iniciada pode continuar. As mutações seguem pela CLI sob a trava de registros. Localmente passaram 128 testes, roteiro offline, instalação, Ruff e Pyright. CI remota aprovada no [PR #20](https://github.com/paulohrodrigues/Lore/pull/20).

### M05

**Sessões do agente**

- [x] Instalar `$historiador` no Codex e o hook de forma idempotente preservando configurações.
- [x] Testar autorização por projeto, contexto delimitado, instruções indevidas e timeout.
- [x] Capturar em A e recuperar em B com agente real, comparar resposta e tokens com e sem memória.

**Evidência** — [Ensaio entre sessões](decisoes/codex.md) e integração aprovados em revisão independente. O Codex propôs a memória em JSON e o chamador local executou a gravação após o sandbox impedir a escrita direta. O Codex recuperou a decisão com fonte após autorização e respondeu SEM DADOS antes e após revogação. Localmente passaram 130 testes, roteiro offline, instalação, Ruff e Pyright. CI remota aprovada no [PR #21](https://github.com/paulohrodrigues/Lore/pull/21).

### M06

**Distribuição**

- [x] Verificar nome disponível para distribuição, licenças, versões e checksums.
- [x] Testar instalação limpa, provisionamento do modelo e recuperação offline por plataforma.
- [x] Testar update com backup, falha de migração, restauração e uninstall preservando memórias.

**Evidência** — [Instalador local Linux](instalacao.md) aprovado após corrigir reutilização de pacote desatualizado e remoção de skill usada por dois Pythons. Foram verificadas a atualização offline, a falha antes da publicação, a restauração da instalação anterior e a preservação do SHA-256 do Markdown após remoção. Esquema v1 mantido. A falha de migração foi simulada, sem mudança real de esquema. Localmente passaram 134 testes, roteiro offline, instalação, Ruff e Pyright. CI remota aprovada no [PR #22](https://github.com/paulohrodrigues/Lore/pull/22).

### Check-in C2

- [x] Reproduzir a experiência entre sessões em instalação limpa. Registrar tempos, relevância, falhas e plataformas suportadas. Confirmar que o hook nunca bloqueia o uso nos cenários testados.

**Resultado e próximo passo** — [C2 com captura assistida](decisoes/codex.md#check-in-c2) aprovado em Linux com Codex. O prompt prosseguiu sem dados na indisponibilidade. Proceder com E01. Manter pendente o teste reservado de M03 e o segundo agente.

## Fase 3

**Evolução da memória**

### E01

**Seleção incremental**

- [x] Identificar revisões novas desde a última consolidação bem-sucedida.
- [x] Agrupar por projeto, escopo, tema e similaridade com limite de lote.
- [x] Testar que repetições da mesma fonte não contam como evidências independentes.

**Evidência** — [Seleção incremental](consolidacao.md) aprovada após corrigir proveniência histórica. Foram encontradas três fontes independentes após fusão e nova revisão.

### E02

**Propostas**

- [x] Definir contratos de criação, fusão, substituição, disputa e nenhuma mudança.
- [x] Preparar `$consolidar` no Codex com autorização para uso do agente e minimização de dados.
- [x] Exibir diferenças e fontes em lore consolidate e testar aprovação e rejeição.

**Evidência** — Propostas locais aprovadas após verificação dos cinco contratos, prévia, aprovação vinculada ao conteúdo e rejeição. A pessoa escolhe o lote fornecido à skill.

### E03

**Aplicação e histórico**

- [x] Recusar ciclos, fontes inexistentes, acesso indevido e revisão base desatualizada.
- [x] Persistir revisão, relações e auditoria com recuperação após interrupção.
- [x] Reindexar afetados e testar reaplicação idempotente por revisões e política.

**Evidência** — Revisão independente aprovada após corrigir a revalidação de evidências, a auditoria UTF-8 e a recuperação de links temporários. A retomada com fonte alterada exige restaurar a revisão aprovada.

### Check-in C3

- [x] Demonstrar migração planejada e depois comprovada de RabbitMQ para Kafka. Conferir busca vigente, histórico e isolamento do segundo projeto.

**Resultado e próximo passo** — C3 aprovado em revisão independente com migração simulada, histórico e isolamento. Reaplicar não duplicou registros. Localmente passaram 141 testes, roteiro offline, instalação, Ruff e Pyright. CI remota aprovada no [PR #23](https://github.com/paulohrodrigues/Lore/pull/23). Seguir com G01.

## Fase 4

**Colaboração**

### G01

**Compartilhamento**

- [x] Associar remoto autorizado da branch órfã ou do repositório separado e manter privados fora de ambos.
- [x] Apresentar arquivos e fontes para revisão e vincular aprovação ao hash.
- [x] Bloquear segredos, referências privadas e mudanças posteriores à aprovação.

**Evidência** — [Revisão e autorização](sincronizacao.md) aprovadas após corrigir verificação de comentários, nomes e redirecionamentos do destino.

### G02

**Sincronização**

- [x] Implementar lore sync com trava, Git sem shell e commit apenas de revisões aprovadas.
- [x] Integrar mudanças sem sobrescrever trabalho e interromper em conflitos textuais ou semânticos.
- [x] Testar envio autorizado, fila offline, retomada e reindexação do diff e alterações locais.

**Evidência** — Aprovado após bloquear referências simbólicas, recuperar o índice Git interrompido e reindexar SQLite na retomada.

### G03

**Dois colaboradores**

- [x] Criar remoto temporário e dois clones com alterações independentes.
- [x] Simular divergência no mesmo arquivo, contradição entre IDs e interrupção de rede.
- [x] Resolver explicitamente, comparar resultados dos clones e auditar arquivos e histórico Git.

**Evidência** — Seis testes com remotos bare locais, incluindo convergência de dois colaboradores nos modos órfão e externo, conflito textual, contradição por assunto, divergência e fila offline.

### Check-in C4

- [x] Confirmar convergência, preservação do trabalho local e ausência de dados privados no histórico de teste. Documentar os limites de forget em clones e backups.

**Resultado e próximo passo** — C4 aprovado em revisão independente com histórico sintético privado ausente no remoto e índice da aplicação preservado. HTTPS e contradições gerais não foram validados. Invalidar não apaga clones e backups. Localmente passaram 147 testes, roteiro offline, instalação, Ruff e Pyright. CI remota aprovada no [PR #24](https://github.com/paulohrodrigues/Lore/pull/24). Seguir com S01.

## Fase 5

**Escala e extensões**

### S01

**Limites medidos**

- [x] Gerar conjuntos reproduzíveis de 1 mil e 10 mil trechos.
- [x] Executar 100 mil e 1 milhão quando viável e registrar limites de hardware.
- [x] Comparar qualidade, percentis, RAM, disco, indexação e recuperação após falha.

**Evidência** — [Relatório e dados de escala](../benchmarks/escala.md) revisados. Ensaios completos com mil e dez mil notas, somente vetoriais com cem mil e um milhão. Dez mil notas incluem 2.111 textos distintos. A entrega caiu de 14/18 para 13/18 com o aumento do volume.

### S02

**Otimizações condicionais**

- [x] Identificar gargalo e definir ganho mínimo e perda de qualidade tolerável.
- [x] Se justificado, comparar ANN, particionamento ou reranking com a referência exata.
- [x] Registrar decisão e testar retorno ao índice exato caso uma otimização seja adotada.

**Evidência** — Revisão independente aprovou o cache de metadados e a leitura Linux por descritor com verificação de conteúdo. A mediana quente caiu de 5,55 s para 461 ms em mil notas. Em dez mil, o p95 quente foi 1,51 s. Mantido FAISS exato em todos os caminhos. A busca vetorial isolada levou 5,46 ms no p95 nesse volume.

### S03

**MCP**

- [x] Versionar contratos de busca, leitura e propostas de memória e consolidação.
- [x] Reutilizar casos de uso e exigir autorização para mutações.
- [x] Comparar resultados e recusas de acesso com a CLI em dois projetos.

**Evidência** — [MCP por stdio](mcp.md) aprovado após alinhar propostas com a validação local, impedir a repetição de entradas inválidas no erro e aguardar as respostas no ensaio de transporte. O servidor propõe sem aplicar mudanças. O Codex recuperou a referência documental com permissão e respondeu SEM DADOS após revogação. Localmente passaram 149 testes, roteiro offline, instalação, Ruff e Pyright. CI remota aprovada no [PR #25](https://github.com/paulohrodrigues/Lore/pull/25). Executado durante as medições independentes de S01 e S02.

### S04

**Segundo agente e versão estável**

- [x] Escolher o próximo agente e documentar o contrato de integração.
- [ ] Executar captura e recuperação entre sessões e testar indisponibilidade.
- [x] Revalidar instalação, rollback e compatibilidade e preparar notas da versão.
- [ ] Validar migração entre esquemas quando houver uma nova versão do formato.

**Evidência** — [Contrato e matriz de compatibilidade](notas-versao.md) revisados. Ensaio Linux offline em diretório temporário com atualização, falha por ausência de modelo, rollback, remoção e conferência do hash da nota privada. O formato v1 permaneceu inalterado. A migração entre esquemas ainda não foi validada. O segundo agente aguarda liberação para testes.

### Check-in C5

- [x] Revisar resultados de escala, paridade das interfaces e limitações conhecidas. Registrar quais recursos e plataformas estão prontos para distribuição.

**Resultado e próximo passo** — Revisão independente concluída para o piloto Linux com Codex. CLI e MCP consultam as mesmas fontes autorizadas, mas o MCP apenas propõe alterações. A versão estável segue pendente. Concluir P03, M03 e o ensaio do segundo agente, além de investigar perda de cobertura e latência em escala. Validação local de S01, S02 e documentação de S04 com 151 testes, roteiro offline, instalação, Ruff e Pyright. Acompanhar separadamente a [CI remota do PR](https://github.com/paulohrodrigues/Lore/pull/26/checks).

## Phase 6

[Retrieval plan](retrieval-90.md). Record evidence, limitations, the decision and next steps at each check-in following AGENTS.md.

- [x] R01 / C6 — reproduce v1 and explain each miss and false positive.
- [x] R02 / C7 — validate two projects with 10,000 distinct texts each and seal the new test.
- [x] R03 / C8 — compare variants and measure complete coverage among 50 candidates.
- [x] R04 / C9 — measure hook delivery, abstention and cost. Freeze the approved candidate.
- [x] R05 / C10 — compare against v1 on the new holdout, validate with Codex and decide whether to promote or retain v1.

### Contribution language

English is the default for new commits, PRs and reviews. Independent review verified both README workflows and local links. Local checks passed with 151 tests, the isolated offline scenario, Ruff, Pyright and installation checks. See the [remote CI checks](https://github.com/paulohrodrigues/Lore/pull/28/checks). Historical commits retain their IDs. Existing Portuguese CLI messages and earlier reports remain. Continue with R01.

### C6 — Approved

[Rank traces and diagnosis](../benchmarks/diagnosis.md) reproduced 13/18 delivered sources and 3/6 false positives. Four questions lost a source at the window and one at fusion. Independent review checked all 72 traces. This measures local source IDs. R02 will score complete passages through the hook. Local checks passed with 153 tests, one offline scenario, Ruff, Pyright and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/29/checks).

### C7 — Benchmark approved, v1 below target

[Development protocol and observations](../benchmarks/hook-trial.md) show 41% complete initial coverage and 64% warm with no valid abstentions. Independent review verified the split, authorization, 600 observations and error accounting. Repeated templates limit generalization. Keep the holdout sealed. R03 will isolate candidate losses. Local checks passed with 155 tests, one isolated offline scenario, Ruff, Pyright and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/30/checks).

### C8 — Candidate coverage approved for development

[Window experiments](../benchmarks/windows.md) recovered all required candidates on 198/200 questions with v1 and 200/200 with entity scoping. Both returned candidates on every negative. Keep production unchanged until R04 measures passage support and actual delivery. Independent review checked all 34 results. Local checks passed with 158 tests, isolated offline verification, Ruff, Pyright and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/31/checks).

### C9 — Frozen for confirmation

[Structured question trial](../benchmarks/attribute.md) improved initial delivery to 188/200 with 92/100 valid abstentions. Warm p95 was 1.01 s. The independent reviewer verified evidence, source checks, trial hashes and the confirmation protocol. This authorizes R05 evaluation, not promotion. The runtime remains v1. Local checks passed with 160 tests, the isolated offline scenario, Ruff, Pyright and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/32/checks).

### English operator guide

[English instructions](guide.md) cover the supported Linux workflows. Independent review confirmed link targets, examples and the corrected Git subject precedence rule in both languages. Local checks passed with 160 tests, the isolated offline test, Ruff, Pyright and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/33/checks). R05 remains the active experiment.

### C10 — Evaluation complete, candidate rejected

[Independent confirmation](../benchmarks/confirmation.md) missed the positive coverage, false positive and abstention targets. Keep v1. Independent review verified 1,200 hook observations and 90 Codex sessions. The candidate's 94% development coverage did not transfer to infrastructure. Future policy confirmation requires new data. Local checks passed with 161 tests, the isolated offline test, Ruff, Pyright and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/34/checks).

### C11 — External retrieval comparison

[The commerce replay](../benchmarks/peers.md) compared ai-memory, QMD and Lore on 9,910 eligible notes. QMD vector search delivered all evidence for 195/200 positives with 100/100 negative returns. Combining its clause search with Lore's subject check at depth 30 yielded 187/200 and 6/100. Independent review verified the rankings, source mapping, scoring and separate 45-question comparison. These are development results without hook deadlines. Keep v1 and test the combination on a new project under the existing hook criteria. Local checks passed with 165 tests, the isolated offline test, Ruff, Pyright and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/35/checks).

### C12 — EmbeddingGemma hook comparison

[Complete evidence on a new travel project](../benchmarks/gemma.md) reached 127/200 for the primary policy, below the required 181. The exploratory parser reached 184/200 and 92/100 valid abstentions with eight negative returns. The 95% Wilson interval for positive coverage was 87.4–95.0%. Warm p95 was 907 ms. Keep v1 and confirm the exploratory parser on a fresh project with independent phrasing before any promotion. Independent review verified the labels, frozen installations, all 2,400 observations, costs and limitations. Local checks passed with 171 tests, the isolated offline test, Ruff, Pyright and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/36/checks).

### C13 — Evidence quality before latency

[Software delivery comparison](../benchmarks/quality.md) measured retrieval independently of deadlines, then replayed both installed Codex hooks. C12 inline recovered 188/200 complete answers without a deadline but returned context on 39/100 negatives. The subject filter recovered 200/200 and returned no unsupported context. It dropped to 110/200 on the paired bilingual stress test. Wide Codex verification recovered 200/200 using only 20 distinct clauses. Keep v1. Confirm this exploratory result on new, independently worded coding tasks with a matched local candidate pool. Independent review verified all 12 recorded artifacts, eligibility, interrupted-run exclusion and paired results. Local checks passed with 178 tests, the isolated offline test, Ruff, Pyright and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/37/checks).

### C14 — Active versions and partial support

[Version selection](../benchmarks/version-evidence.md) compared Qwen3 and Codex on 32 synthetic coding requests. Both recovered all required evidence. Qwen3 returned 74 extras at 0.5. Codex returned 32 exact sets on both the matched pool and a fused shortlist from 10,464 eligible notes. Independent review verified all five artifacts, the scope of the synthetic data, tie sensitivity and the corrected depth-ten result. Keep v1. Test wider fusion on new questions with omitted versions, conflicting numbers and unrelated products sharing identifiers before considering promotion. Local checks passed with 184 tests, the isolated offline test, Ruff, Pyright, CLI and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/38/checks).

### C15 — Ambiguous versions and shared identifiers

[Ambiguity evaluation](../benchmarks/ambiguous-scopes.md) found every required passage and both sides of all 32 conflicts with 32 fused candidates. Both Codex instructions selected 128 exact source sets including 48 abstentions. Keep the shorter baseline and retain v1. The fixture reuses 16 templates. Next test independently worded requests where conflicting evidence can fall outside the shortlist. Independent review verified eligibility, conflicts, 256 prompt hashes, costs and C14 reproducibility. Local checks passed with 188 tests, the isolated offline test, Ruff, Pyright, CLI and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/39/checks).

### C16 — Hidden conflicts

[Conflict visibility](../benchmarks/hidden-conflicts.md) improved from 9/12 to 12/12 using wider fusion and folder diversity. With one rule deliberately hidden the baseline selected it in 10/12 cases, while the scoped prompt abstained on all 12. Independent review verified all nine artifacts and 216 sessions. Keep v1. Test final answers with both sides versus no sources, including mixed or absent folder metadata. Local checks passed with 193 tests, the isolated offline test, Ruff, Pyright, CLI and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/40/checks).

### C17 — Final answers and folder sensitivity

[Clarification experiment](../benchmarks/clarification.md) found that guided Codex answers explained both rules and requested the missing condition in 12/12 cases. Mixed folders hid every conflict. Exploratory content diversification recovered 12/12. Keep v1 and test similar exceptions on fresh data. Independent review verified 72 responses, judgments, isolation and rankings. Local checks passed with 197 tests, the isolated offline test, Ruff, Pyright, CLI and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/41/checks).

### C18 — Similar rules and exceptions

[Candidate comparison](../benchmarks/exception-coverage.md) covered 200/200 supported requests and exposed both alternatives on 100/100 ambiguous requests at depth 32. At ten, the exploratory comparison found eight lost complete requests at MMR weight 0.5. Independent review reproduced the rankings and checked fixture binding. Keep v1. Test selection under the actual source and byte limits before promotion. The six templates cannot establish general performance. Local checks passed with 200 tests, the isolated offline test, Ruff, Pyright, CLI and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/42/checks).

### C19 — Evidence under the production byte budget

[Production packer replay](../benchmarks/packed-evidence.md) delivered complete evidence on 186/200 supported profile requests at MMR weight 0.75. Source precision was 22.3%. Keep v1 and check the installed candidate on fresh data with genuine negatives. Independent review verified all ten rows, including partial passages, byte limits and provenance. Local checks passed with 202 tests, the isolated offline test, Ruff, Pyright, CLI and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/43/checks).

### C20 — Installed evidence and paired Codex answers

[Field service trial](../benchmarks/field-service.md) recorded 1,200 installed hook requests on 10,000 distinct synthetic notes. Initial candidate coverage reached 197/200 with 81/100 valid abstentions and 17 unsupported returns. The paired Codex sample scored 27/30 supported answers with citations and 15/15 abstentions. Only one sampled negative received irrelevant context. Keep v1. Check attribute agreement on fresh development data before a new holdout. Independent review approved the experiment after verifying all recordings, source eligibility, prompt hashes, metrics and cost logs. Local checks passed with 209 tests, the isolated offline test, Ruff, Pyright, CLI and installation. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/44/checks).

### C21 — Field service peer comparison and repeated logs

[Peer benchmark](../benchmarks/field-peers.md) compared six configurations across five local tools and recorded 270 new Codex sessions. Experimental Lore delivered complete evidence on 197/200 initial requests with 17 unsupported returns. Mem0 with BM25 reached 161/200 directly and 196/200 with Lore selection. On 100,000 notes with 10,000 unique texts, experimental ranking fell to 101/200. Collapsing duplicates after fusion recovered 30 questions. Keep v1 and evaluate earlier duplicate handling and attribute matching on fresh data. Letta had no comparable local ranked interface in the inspected CLI. Independent review approved the experiment and verified the exports, rankings, sessions and scale records. Local Ruff, Pyright, 225 tests, the isolated offline test, CLI and installation passed. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/45/checks).

### C22 — V2 Alpha 1 baseline

The [release notes](notas-versao.md) identify the approved C21 source commit and separate package and retrieval versions. Independent review verified the unchanged runtime, wheel metadata, installed CLI, documentation links and nine C20 hashes. A disposable wheel installation reproduced the frozen candidate. No new inference or reserved evaluation was performed. Keep v1 as the installed default while adding opt-in integration. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/46/checks).

### C23 — Independent label review and original reserved benchmark

Independent AI review approved all 48 labels before retrieval. The [M03 recording](../benchmarks/portal-v1.md) shows 19/19 hybrid candidate hits and 18/19 delivered IDs with 3/5 unsupported returns. This small ID-level evaluation cannot confirm complete passages. The split is consumed. Independent review verified the report, frozen inputs and model hashes. Local Ruff, Pyright, 225 tests, one offline test, CLI and installation passed. [Remote checks](https://github.com/paulohrodrigues/Lore/pull/47/checks).

### C24 — Opt-in v2 retrieval

The [Alpha 2 integration](notas-versao.md) supports per-project rollback, verified model loading, early deduplication, multiple sections and code-free questions. Independent AI and architecture review rejected the first implementation after 128 distinct passages crowded out the second requested code. The regression failed on the prior runtime and passed after reserving qualifying candidates before global cuts. Review then approved integration after 34 focused checks and a separate FAISS reproduction.

Local CI commands passed, including 233 tests and one offline check with only Unix sockets. A separate Linux installation exercised offline v2 install, update, rollback and removal with cached dependencies. Two synthetic Git application scenarios checked hook delivery, revocation and v1 fallback. Codex supplied all six rule parameters. These are development examples. Remote CI and the independent [deployment evaluation](retrieval-90.md) remain separate checks.

### C25 — Stable Linux release with Codex

[PR 47](https://github.com/paulohrodrigues/Lore/pull/47) and [PR 48](https://github.com/paulohrodrigues/Lore/pull/48) passed remote checks and main CI. The [deployment trial](../benchmarks/deployment.md) met the prospective release criteria. Independent AI review checked the labels before retrieval and reconstructed all 1,200 observations and 90 paired prompts after the trial. Alpha 2 delivered complete evidence on 192/200 initial positives. Codex returned 28/30 correct cited answers and abstained on all 15 negatives. Warm p95 exceeded the aspirational latency target.

A subsequent local clone exposed a physical batch limit that prevented longer documents from being indexed. Independent review approved 2.0.0 after testing the correction with real weights and checking all 22 installed Python sources. Two of three documentation checks succeeded on cold and warm runs. The rollback instruction was missed. Both synthetic application checks reproduced the earlier context byte for byte. Managed offline install, update, rollback and removal passed, as did 237 local tests, one socket-restricted test and the remaining workflow commands. Remote release CI is tracked separately on the PR and tag.

Scope is Linux x86-64 with explicit v2 selection and rollback to v1. The second agent check in S04 remains deferred by request. Migration testing is conditional on a future schema change. No private third-party repository was used.

### C26 — Bilingual README handbook

The [English](../README.md) and [Brazilian Portuguese](../README.pt-BR.md) guides cover setup, storage, permissions, architecture decisions and recovery. The comparison separates historical peer results from the Alpha 2 deployment trial and stable documentation check. Independent AI review approved both guides and the three repaired benchmark links.

All six Mermaid diagrams rendered locally in Chromium. Local checks covered 86 internal links and anchors, the private RabbitMQ example, shared-only exclusion and an isolated Codex profile. The trial used a local clone of the release tag and cached model files. A less specific query produced no result, so the instructions use a tested question and explain how to diagnose empty results. Ruff, Pyright, 237 tests, one isolated offline test and the installer passed locally. Hosted CI is tracked on the documentation PR. Future benchmark updates should preserve the tested version and workload beside each result.

### C27 — Memory Workspaces

- [x] W1. Explicit membership and shared note lifecycle. Independent review caught private references in invalidation reasons. Both scopes now reject them before writing.
- [x] W2. Dedicated branches and restore. Review reproduced two repositories claiming the same local label. The owner registry now prevents a second binding and preserves restoration on another profile.
- [x] W3. Project-first recall and additional Codex consent. Review found that a shorter global rule could replace an oversized workspace rule. Both engines now preserve conflict precedence even if the earlier passage cannot fit.
- [x] W4. Bilingual documentation and release validation. Independent AI review approved all revisions. The reviewer exercised all three storage modes and a bare Git restore. The [small installed test](memory-workspaces.md#w3--installed-adapter-smoke-test) observed complete warm evidence on 4/4 with inherited decisions, up from 1/4 without them. Both arms missed the first cold request.

Local workflow checks passed, including 251 tests, one isolated offline test and the managed Linux lifecycle. Downgrade to 2.0 preserved a private note and refused dedicated sync. Remote CI runs separately on the PR, main and tag. No live third-party repository was used. The release keeps project storage and dedicated binding choices explicit. It does not transfer a local project label or migrate existing sync history.

### C28 — Guided setup and single-project remote binding

The installed CLI accepted the same destination in direct and guided modes without network access, returned identical JSON and preserved the application repository. A second project skipped binding at init and kept its dedicated workspace destination when a conflicting single-project binding was attempted. Independent review flagged terminal echo and malformed hostnames. The revised wizard hides terminal input for the destination. Invalid hosts fail before initialization. Review approved the revised code after 36 focused checks including a real terminal, IPv6 and internationalized domains.

Local CI passed 268 tests plus one isolated offline test, formatting, lint, typing and native installation. Separately tested setup with only Unix sockets and checked 94 local README links. The release does not test connectivity during init. Hosted PR, main and tag checks are separate from local validation.

### C29 — Guided installation and maintenance on Linux

- [x] Bootstrap managed Python and the locked release with a stable user launcher. A temporary home without uv on PATH exercised the verified uv download, v1 bootstrap and confirmed removal. Tagged local Git fixtures exercised install and update. Migrating a 2.2.0 installation to v2 and rolling back preserved the Codex hook.
- [x] Verify model consent and project permissions. Two temporary projects used real cached EmbeddingGemma and BGE-M3 weights. Guided init prepared text and vector indexes. Private RabbitMQ evidence was present in ordinary v2 recall and absent with shared-only access. Removal preserved the private note, grants and model cache.
- [x] Independent review rejected inherited Git repository variables. The fixed bootstrap isolated both install and update in real Git fixtures and rejected a redirected launcher directory. Review approved after 38 focused checks and 22 additional onboarding, index and diagnostic checks.
- [x] Local validation passed formatting, lint, strict typing, 278 tests, one additional installed offline scenario with IP sockets disabled, CLI help and the native installation workflow. Checked 115 internal documentation links. No live Codex account or fresh model download was required.

Hosted PR, main and release tag CI remain separate gates. Verify the public installer against the tagged source before publishing the release. The managed workflow targets Linux x86-64 and leaves shell profile changes to the user.

### C30 — Natural recall and Codex follow-up

- [x] Reproduced the semantic cutoff with a local note. Validated all seven variants and both unrelated controls. Only synthetic notes and aggregate measurements are published.
- [x] Added anonymous v2 explanations for direct project queries and a bounded title lookup after empty original selection. [The comparison](informal-recall.md) covers 405 synthetic queries, oracle keywords, QMD, latency, peak memory and index sizes. All 255 expected passages appeared in the top three with six negative returns out of 150, unchanged from 2.3. The templates were known during development.
- [x] Exercised a warm isolated Codex hook, the installed skill, authorization changes, empty evidence and fallback to an alternate phrase. An independent skill trial found the right decision and identified missing pricing evidence. The skill now clarifies that two alternatives refer to the same question.
- [x] Independent review rejected edge-letter deletion because Preact matched React. Restricted correction to internal omissions. Review approved with 39 focused checks including the regression. Local workflow passed formatting, lint, typing, 298 tests, a separate installed offline test with IP sockets disabled, CLI help and native installation. Verified 107 local documentation links and validated the skill package.

Hosted PR, main and tag checks are separate gates. Verify the published installer and Codex skill in an isolated home. Follow up with unseen conversational prompts and multi-section notes. Hook success on a warm daemon does not guarantee cold-start delivery or automatic skill selection.

### C31 — Reliable first-turn delivery to Codex

- [x] Measured 2.4 in an isolated project. One of three cold prompts and a delayed-start control missed the note. All warm controls succeeded. A timeout is plausible for the field report but was never confirmed.
- [x] Added authorized startup, scoped guidance, adaptive prompt timing and bounded transport retry. Both events recheck access. Added project-local last-event diagnostics without prompts or evidence. Installation migrates the former handler and preserves other integrations.
- [x] The [installed comparison](codex-delivery.md) passed direct, delayed and concurrent checks on 2.5. A loopback recorder captured the expected private note in 3/3 first requests from Codex CLI 0.178.0 with access to all notes. Shared-only and disabled access excluded it. No live model answer was evaluated.
- [x] Independent review approved after 39 focused checks and a separate workspace revocation test. A grant change before retry now reports denied without counting a second attempt. Local workflow passed formatting, lint, strict typing, 305 tests, a separate offline test with IP sockets disabled, CLI help and native installation. Verified 122 local documentation links.

Hosted PR, main and tag checks are separate release gates. Verify the public installation and upgrade path in temporary profiles. Users must review both events in Codex. Monitor startup cost for profiles with multiple active projects and distinguish local emission from model use.

## C32 — Session decision capture

- [x] Independent plan review approved. Preserve explicit private capture and project grants.
- [x] Isolated three-topic trial created two records and recognized the third. Exact retry wrote none. A separate Codex trial excluded an unconfirmed proposal. See [measurements and limits](session-capture.md).
- [x] Local formatting, lint, strict typing and skill validation passed.
- [x] Local pre-review suite passed 309 tests plus one isolated offline CLI test and Linux managed installation. PR review caught a hypothesis being counted as a confirmed decision. Added a regression and required the decision claim kind.
- [x] Corrected implementation at 6a73bf1 passed 310 local tests, one offline CLI test with IP sockets disabled, managed install and offline reinstall on Linux. Independent review approved after 16 focused tests. All eight remote push and PR checks passed on the corrected implementation ([PR 56](https://github.com/paulohrodrigues/Lore/pull/56)).
- Release follow-up — verify main, tagged installer and upgrade from 2.5 in disposable profiles. Observe longer sessions and paraphrase collisions before broadening automation.

## C33 — Automatic capture

- [x] Independent plan review approved C33–C44. Require current project access at staging and publication. Keep ambiguous notes pending.
- [x] Three concurrent disposable Git projects used the same session key with Portuguese, English and Spanish choices. Installed CLI staging and synthetic Stop produced one searchable private record each, zero pending. Stop took 0.31–0.33 s, 36,860–37,292 KiB peak RSS and 400–422 bytes of Markdown per project.
- Local focused tests cover default off, unavailable warmup, retries, validation, review and revocation. This measures the structured path, not live agent compliance. Require full local CI, independent code review and remote checks before merge. Next test compaction.

- [x] C33 merged in 3e19200 after independent approval and eight hosted checks. Local workflow included 311 passed plus the network-isolated CLI, static checks and native install.

## C34 — Preserve staged decisions before Codex context compaction

Save staged decisions at PreCompact with the same authorization, lock and idempotence as Stop. An isolated non-Git test interrupted the second write, replayed the queue without Stop and raced concurrent hooks. All four decisions survived and a separate session remained pending. Unstaged decisions remain unknown. Test coverage uses synthetic lifecycle events. Next reconcile identified topics.


- [x] C34 merged in 0817557 after independent approval and eight hosted checks. Local workflow included 312 passed plus the network-isolated CLI, static checks and native install.

## C35 — Audit identified session topics against active decisions and pending notes

Compare explicitly identified topics with active decisions and session-scoped staging. The five-topic fixture distinguishes exact, pending, missing, open and skipped, with one of three confirmed covered. Test duplicates, multiline decisions, revoked access, invalidation and empty denominator. No inferred hidden topics.

At C34 a separate in-process pre-compaction trial took 0.287 s at 50 records, 2.834 s at 500 and 5.469 s at 1,000 (41,556 KiB peak RSS, 415,560 Markdown bytes). Track real hook deadlines and retry cost under C44. Next evaluate semantic overlap.

Independent review found duplicate counting for multi-source decisions. Reject repeated title/text pairs and index matches once by title and source. The regression requires one of two confirmed topics covered.

- [x] C35 merged in 22cb5a3 after independent approval and eight hosted checks. Local workflow included 314 passed plus the network-isolated CLI, static checks and native install.

## C36 — Find possible duplicate decisions with local embeddings

Rank up to five active private decisions per proposed note using local document cosine. Recheck access and revisions before returning IDs. Never retire or suppress a decision on similarity.

A disposable EmbeddingGemma trial matched three Portuguese paraphrases at 0.905, 0.809 and 0.825 versus zero literal body matches. The unrelated control peaked at 0.497. An opposite stock rule scored 0.968, demonstrating why results require review. Local model load took 1.65 s and comparison 0.65 s with 704,672 KiB peak RSS, 1,249 note bytes and no saved vectors. Small exploratory sample, no universal threshold. Next exercise long sessions.


- [x] C36 merged in 0949ed0 after independent approval and eight hosted checks. Local workflow included 315 passed plus the network-isolated CLI, static checks and native install.

## C37 — Exercise long Codex sessions across projects and repeated compactions

Replay 240 synthetic turns across two projects and three reused session IDs. Duplicate staging and compaction, missing Stop events and 60 unresolved turns yielded exactly 180 expected private decisions after reopening. Test queue capacity without eviction. Focused run took 36.04 s at 51,340 KiB peak RSS. These tests supply structured decisions and do not evaluate model compliance.

An additional installed hook trial against 1,000 records took 4.48 s for PreCompact. A four-second lock delay triggered the timeout, retained the one pending decision and allowed Stop to finish in 4.76 s with zero pending. Next evaluate linked evidence.


- [x] C37 merged in 9fd3d15 after independent approval and eight hosted checks. Local workflow included 317 passed plus the network-isolated CLI, static checks and native install.

## C38 — Include directly referenced evidence within the v2 recall budget

C38 tests the hypothesis that explicit source links improve complementary recall without displacing direct matches. An isolated v2 fixture delivered both expected records instead of one, rejected an unrelated code and preserved the direct answer under a tight budget. Test cyclic, retired and private sources. No extra inference. This small example does not establish aggregate gains. Next propose decision updates.


- [x] C38 merged in f9f7f2b after independent approval and eight hosted checks. Local workflow included 318 passed plus the network-isolated CLI, static checks and native install.

## C39 — Propose revision-checked replacements for changed private decisions

Detect changed active private decisions with matching titles or a later explicit source link. Return the last twelve revision-bound proposals. Applying an approved adopt proposal preserves the newer ID and decision type and links the retired record. Eight focused tests passed including a reversal, unrelated note, stale preview and revocation. Requires separately saved decisions. Recency and matching titles cannot prove supersession. Next diagnose gaps.

Review found that valid single-newline Markdown hid changes. Compare the entire trimmed body after the heading and test equivalent spacing.

- [x] C39 merged in da34ccf after independent approval and eight hosted checks. Local workflow included 320 passed plus the network-isolated CLI, static checks and native install.

## C40 — Explain Codex retrieval outcomes without logging evidence

Explain the last local prompt outcome and processing stage. Distinguish empty results from budget truncation, failed lookup, timeout and denied access. Hide prior reports in explanation mode when access is off. Eight focused tests passed, including redaction and partial delivery. A report cannot prove model use or identify an omitted note. Next inspect authorized Git history.

Review identified that failed workspace inheritance also marks the response truncated. Propagate the redacted failure flag and distinguish legacy partial responses from verified budget cuts.

- [x] C40 merged in 9a740bb after independent approval and eight hosted checks. Local workflow included 322 passed plus the network-isolated CLI, static checks and native install.

## C41 — Recover reviewed project decisions from bounded local Git history

Preview up to 50 locally reachable commit subjects as untrusted drafts. Skip oversized commits, common secret patterns, URLs and email addresses. Require private access and explicit confirmation with rewritten decision text, verify the full hash against HEAD and reuse idempotent publication. Eleven session tests passed including orphan history, unsafe refs and revocation. Filtering cannot guarantee detection of all sensitive text. Next consolidate exact duplicates.

Review found the preview window exceeded the batch note limit. Align both at 50 and test the boundary.

- [x] C41 merged in 0691828 after independent approval and eight hosted checks. Local workflow included 323 passed plus the network-isolated CLI, static checks and native install.

## C42 — Consolidate equivalent decisions while retaining sources and audit history

Suggest coalescing identical active private decisions with the same tags and expiry. Preserve the retained decision ID, combine sources, mark earlier records superseded and revalidate the preview. Keep semantic lookalikes advisory. Verify stale rejection, replay, contradictions and coverage through multiple generations. Next add a repeatable capture and retrieval benchmark.


- [x] C42 merged in 07d61ce after independent approval and eight hosted checks. Local workflow included 325 passed plus the network-isolated CLI, static checks and native install.

## C43 — Continuously measure private capture and v2 evidence delivery

Run deterministic private staging, lifecycle hooks, reopening and v2 retrieval in every quality job. Report capture, conditional recall, complete answers, extras, misses, unanswerable cases and Linux resource use separately. The synthetic provider checks interfaces only. A real local EmbeddingGemma run missed queries 2 and 6. Keep this baseline and investigate before resource tuning.


- [x] C43 merged in a91281e with independent approval and green hosted CI. Local checks passed 326 tests plus offline CLI, installation and the pipeline gate.

### C43 follow-up

Combine exact title and semantic evidence for short conjunctions and permission questions. Preserve direct hits. On the local development set, Gemma recovered 8/8 required occurrences versus 5/8 before, and both unanswerable controls remained empty. Informal suite unchanged at 255/255 positives and 6/150 false returns. See benchmarks/README.md for costs and limitations. No field-quality claim.
Review caught a wrong-aspect cache hit. Require matching action and topic, and include the cache security control in the local model comparison. Updated Gemma result retained 8/8 and rejected 3/3 negatives.

- [x] C43 retrieval correction merged in d0e8616 after independent approval and eight hosted checks. Local workflow included 327 passed plus the network-isolated CLI, static checks and native install.

## C44 — Control project model residency and reuse validated Markdown headers

Keep startup warmup and 300 s idle as defaults. Allow per-project lazy loading and explicit idle timeout. Status checks no longer extend residency. Reuse the validated safe YAML node during construction to reduce scanning work without changing canonical serialization. One installed PreCompact check completed in 4.25 s at 1,002 prior records versus 4.48 s at 1,000 previously. This still leaves limited headroom on large projects.

A temporary Linux profile used EmbeddingGemma and the same saved decision with a three-second idle interval. Startup with warmup took 1.152 s and 693,744 KiB daemon RSS versus 0.004 s and no daemon in lazy mode. First prompt took 0.155 vs 1.764 s. Second took 0.098 vs 0.196 s. Both expired, reactivated and emitted the expected evidence on all attempts. Project files occupied 62,447 vs 62,448 bytes. Active model residency remained about 715,000 KiB. One exploratory run per setting. Measure more projects before changing defaults.

- [x] C44 merged in 0117ab3 after independent approval and eight hosted checks. Local validation passed formatting, lint, strict typing, 328 tests, one isolated offline test, the pipeline benchmark, CLI help and Linux native installation and reinstall.

## Acceptance across sessions

A Codex agent in a disposable shop received the installed SessionStart instructions and a request for a team summary. It staged two explicitly confirmed decisions (cart retention and cancellation history) and omitted a speculative PDF export. The installed Stop handler drained the queue. With a different session identifier, the EmbeddingGemma prompt hook returned the correct source for both natural questions and no evidence for the PDF. The harness invoked lifecycle events explicitly. It did not exercise interactive hook trust, live compaction or the final answer of a second model.

Keep measuring unscripted sessions, large-store timeouts, false returns and missed topics. The small development set and synthetic workloads do not establish 90% field success. Release packaging is separate from the merged development branch.

### C45–47 · Focused retrieval

- [x] Independent plan and implementation reviews. Compare the same eligible sections, question labels and byte budgets. Use at most two extra FTS5 searches with no additional embedding. Keep numeric codes on the existing path.
- [x] The original local Codex hook replay improved from 21/24 to 24/24 required sources and from 19/22 to 22/22 complete questions. Only the three missed questions changed. Both runs emitted six extras on positives and abstained on 4/4 controls. A separate selector probe added seven unsupported aspects (all empty), three paraphrases and one two-part question (all complete after the change). This is development evidence.
- [x] The minimum score of 0.40 and relative window of 0.14 reuse existing selection criteria. A unique single-aspect winner can reach 0.32 with a 0.15 lead. These are exploratory cutoffs, chosen after inspecting misses. No global threshold change. Extra direct evidence can displace linked sources under a tight budget. Co-occurrence cannot prove that the note answers a question.
- [x] Independent tests covered scope, weak matches, duplicate titles, revisions, ambiguity and diagnostic redaction. An additional shop trial exposed a two-part question with a hyphenated word. After extending the rule introduction and token handling, both sources arrived and the reviewer approved again.
- [x] The 405-query informal selector run retained 255/255 positives and six false returns on 150 controls. Median selection was 71.51 ms before and 73.51 ms after, with 741920 and 742020 KiB peak RSS and 675885 serialized index bytes each. Concurrent workloads limit timing comparisons. The separate local model lifecycle run covered 8/8 required references and abstained on 3/3 controls.
- [x] Local Linux workflow passed with Ruff, Pyright, 340 tests, lifecycle gate, one offline test restricted to Unix sockets and two installer checks. Hosted CI and exact-head review remain separate merge gates.

### C48–49 · Scale and Codex capture

- [x] PR #71 passed independent review and all eight hosted checks before merge. The local scaled hook replay improved from 21/24 to 23/24 sources with the same six extras and no false returns on four controls. The accent question remains open in the larger store.
- [x] Added a [public comparison and reproduction steps](focused-recall.md). With 240 generated passages added, the selector recovered 9/9 references compared with 6/9 previously. Both versions returned related evidence on two of six unsupported questions. Track unsupported actions and fresh paraphrases separately.
- [x] In a disposable Codex trial, two confirmed rules were staged, saved and emitted. A conflicting correction remained pending until explicitly adopted. A post-update timeout required a prepared retry. Verify interactive hook trust, stale-index timing and downstream use separately.
- [x] Independent validation and local Linux gates passed with 341 tests, the offline test under Unix socket restrictions, lifecycle replay, type and style checks, and installer checks. Require review of the published commit and hosted CI before merge.

### C50–53 · Explicit decision corrections

- [x] Plan and independent implementation review. Review caught source reuse through padding. The final check normalizes both legacy queue entries and persisted references, including under the records lock. The reviewer reproduced the fix with ordinary and nonbreaking spaces. All 40 targeted tests passed independently.
- [x] Session-bound review and confirmed replacement preserve private scope and history. Competing or stale targets, reused sources, expired decisions and generic proposal bypass are excluded. A crash during publication resumes through the journal. Same-thread replay clears the queue without duplicating the replacement. User intent is asserted by the caller. Lore does not inspect transcripts.
- [x] Warm prompt retrieval retains the overall five-second deadline. Unchanged projects can also wait longer on a stalled daemon. Inventory indices expose gaps in a supplied list and cannot detect an unlisted decision.
- [x] In an isolated shop, a Codex agent staged two decisions, skipped a tentative idea and an exclusion, and applied the explicit replacement without a command in the product request. Focused lookup returned the new rule. A combined follow-up still omitted one topic. C54 investigates that miss. These were injected hook events, not live interactive scheduling.
- [x] Local Linux checks passed including Ruff, Pyright, 349 tests, one offline test restricted to Unix sockets, lifecycle and both installer checks. Exact commit review and hosted CI are separate gates.

### C54–55 · Acceptance and packaging

- [x] PR #73 passed independent review of the published commit and eight hosted checks before merge. A separate plan and implementation review approved the [acceptance follow-up](focused-recall.md#270-acceptance-follow-up). All 24 targeted tests passed independently.
- [x] Recovered 12/12 confirmed replacements in a disposable board, including reversals. The revised hook recovered both current shop decisions and 24/24 scaled board references. The 405 informal prompts retained 255/255 positive hits with six false returns across 150 controls. The separate public selector fixture retained two false returns. No field success rate is implied.
- [x] In temporary managed Linux homes, verified clean installation, upgrade from 2.6.0 with an unchanged UUID and revision, post-upgrade replacement, historical lookup, rollback and return to 2.7.0. Models already existed locally.
- [x] Linux workflow passed with 350 tests plus one offline CLI test under Unix socket restrictions, Ruff, Pyright, lifecycle and installer checks. Hosted PR, merge and tag checks are separate publication gates. Verify the published installer and managed update in disposable homes.
