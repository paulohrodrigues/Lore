# Lore — v2.0.0

[English](README.md) · **Português (Brasil)** · [Guia operacional em inglês](docs/guide.md)

Lore é uma ferramenta de memória local para agentes de programação. Salve decisões em Markdown, recupere as fontes vigentes e escolha o que compartilhar com o Codex.

[Plano de implementação do Lore](docs/plano-implementacao.md) · [Meta de recuperação](docs/retrieval-90.md)

[Checklist de execução e check-ins](docs/checklist.md)

[Resultados de escala](benchmarks/escala.md)

[Notas da versão](docs/notas-versao.md) · Versão do pacote Python `2.0.0`

**Versão estável para Linux x86-64 e Codex.** Siga o [guia de instalação da v2](docs/guide.md#managed-installation) e ative a busca v2 por projeto. Projetos sem configuração continuam na v1 para preservar os modelos e permissões existentes. No [teste sintético da Alpha 2 com 10 mil notas](benchmarks/deployment.md), a v2 entregou todas as evidências em 192 de 200 perguntas. O Codex acertou 28 das 30 perguntas da amostra com as fontes corretas e se absteve nas 15 sem resposta.

A [comparação de busca](benchmarks/field-peers.md) avalia o Lore experimental e cinco ferramentas locais com as mesmas 300 perguntas sintéticas. O estudo também mede o efeito de registros de atividade repetidos na entrega das evidências.

## Desenvolvimento

Com uv instalado, execute na raiz do projeto.

```sh
uv sync --locked
uv run lore --help
uv run lore --version
```

## Opções globais

Use as opções globais antes do comando, por exemplo `lore --timeout 2 --verbose search RabbitMQ --json`.

- `--timeout` aceita de 1 a 3600 segundos por espera de trava local, bloqueio do SQLite ou chamada do Git. Uma operação pode fazer várias esperas. Sem a opção, os limites são 5 segundos para as travas locais e o SQLite da busca, 1 segundo para a leitura de diagnóstico do SQLite e 30 segundos para cada chamada do Git.
- `--verbose` envia o nome do comando e a duração em milissegundos para stderr, preservando o JSON em stdout. A linha de duração não inclui o conteúdo da consulta, o projeto ou os caminhos.
- Se uma trava ou um processo Git exceder o prazo, a CLI retorna o código 4. A leitura de diagnóstico pode indicar um índice indisponível enquanto os totais do Markdown continuam acessíveis.

## Inicializar um projeto

Execute na pasta do projeto que receberá as memórias, apontando para a instalação de desenvolvimento do Lore. No Linux, por exemplo

```sh
~/ia-projects/Lore/.venv/bin/lore init --project lore-cobaia --json
```

| Opção na primeira execução | Comportamento |
|---|---|
| `--storage git-orphan` (padrão) | Cria a branch local `lore/memory` com um commit raiz contendo apenas `.lore-memory` e abre um worktree externo |
| `--storage git-external` | Cria um repositório Git local independente, sem remoto configurado |
| `--storage local` | Usa um diretório sem versionamento, inclusive fora de projetos Git |

O nome opcional `--project` é um rótulo. Worktrees do mesmo repositório compartilham a associação. O comando exibe o caminho de `memories`. Com `--json` também mostra as pastas privadas e de índices, ambas fora do worktree. O diretório padrão no Linux é `~/.local/share/lore/projects/<id>/`.

Repetir o comando preserva a escolha. Trocas de estratégia e colisões de branch são recusadas. A inicialização não faz fetch, push nem merge. Se uma referência remota de memória já for conhecida e faltar a branch local, a inicialização para antes de criar histórico divergente. A branch órfã compartilha as permissões do repositório. Um push manual de todas as branches também pode publicá-la.

## Capturar e consultar uma memória

Use [decisao.md](examples/decisao.md) como modelo. O exemplo a seguir pressupõe um projeto inicializado com o nome `lore-cobaia`. Em outro projeto, ajuste o campo `project` em uma cópia fora da árvore de código e gere outro UUID. O arquivo de entrada permanece onde você o criou.

```sh
LORE="$HOME/ia-projects/Lore/.venv/bin/lore"
"$LORE" capture --file "$HOME/ia-projects/Lore/examples/decisao.md" --json
"$LORE" show 550e8400-e29b-41d4-a716-446655440000
```

- O cabeçalho YAML aceita até 16 KiB e o Markdown completo até 256 KiB em UTF-8. Inclua um título de nível 1, conteúdo, autoria e datas UTC. O [schema v1](src/lore/memory.py) define os campos e os valores aceitos.
- Sem `visibility`, a memória fica privada. Para gravar na pasta compartilhável, revise o documento, defina `visibility: shared` e use `capture --approve-share --file CAMINHO`. Isso não cria commit nem publica o arquivo. A detecção de segredos é heurística e não substitui a revisão.
- A captura inicial retorna o UUID. Com `--json`, retorna também os metadados e o SHA-256 da representação normalizada. O comando `show` aceita `--json` e inclui o corpo. Um UUID repetido é recusado sem sobrescrever o arquivo existente.
- Os dois comandos aceitam `--project` para conferir a associação atual. Um nome divergente gera conflito. A CLI envia diagnósticos a stderr e usa código 2 para uso inválido, 3 para arquivo ou configuração inválida ou indisponível e 5 para conflito.

## Buscar e reconstruir o índice

No mesmo projeto, com a variável `LORE` do exemplo anterior, execute

```sh
"$LORE" search RabbitMQ
"$LORE" search "fila pedidos" --top-k 5 --json
"$LORE" rebuild --json
```

A busca textual exige todos os termos na mesma seção, incluindo o título do documento. Usa SQLite FTS5 e BM25, retorna até 10 memórias por padrão e seleciona o melhor trecho de cada uma. O resultado JSON inclui UUID, revisão, fontes, visibilidade, identificador e hash do trecho. Uma consulta sem correspondência retorna uma lista vazia. Apenas memórias ativas e dentro da validade entram na resposta. A consulta local inclui as privadas.

O índice local fica em `indexes/metadata.sqlite` e contém texto privado. Mantenha-o fora do Git. A primeira busca cria o índice. As seguintes leem os arquivos Markdown diretamente nas pastas privada e compartilhável, sem percorrer subpastas. O Lore compara hashes e atualiza os trechos alterados mesmo antes de um commit. Um nome livre como `pedidos.md` preserva a identidade pelo cabeçalho. Se o nome for um UUID, deve coincidir com o do registro.

Use `rebuild` após corrupção ou descarte do índice. Ele monta outra base e só substitui a anterior após processar os arquivos. Um Markdown inválido ou uma identidade duplicada interrompe a operação para evitar resultados desatualizados. Código 4 indica falha do SQLite.


Para validar uma instalação não editável como na CI, execute os passos de [ci.yml](.github/workflows/ci.yml).

## Vigência e histórico

`show` e `search` consultam por padrão os registros ativos a partir de `valid_from` e antes de `valid_until`, quando definido. No projeto atual, use `--history` para incluir também registros fora de vigência. Para invalidar uma memória, substitua `ID` pelo UUID retornado na captura.

```sh
"$LORE" forget ID --reason "Decisão corrigida pela equipe"
"$LORE" show ID --history --json
"$LORE" search RabbitMQ --history
```

A invalidação preserva o corpo e registra `status: invalidated`, o motivo, a data UTC e o hash da revisão anterior no Markdown. O histórico registra a transição de estado. Ele não mantém uma cópia de cada edição manual. Quando o motivo é omitido, a CLI registra que a invalidação foi solicitada pelo usuário. A revisão invalidada dispõe de até 16 KiB adicionais para os metadados de histórico, inclusive em memórias que já atingiram os limites da captura.

Uma memória compartilhada requer `--approve-share` também na invalidação. O motivo ficará no mesmo arquivo compartilhável. Não inclua informações privadas. O comando não envia nada ao remoto, não apaga cópias físicas e não altera o histórico Git. A próxima busca atualiza o índice antes de consultar os resultados.

## Estatísticas e diagnóstico

```sh
"$LORE" stats --json
"$LORE" doctor --json
```

Em um projeto inicializado, `stats` conta os documentos por estado e visibilidade e informa quantos estão vigentes. O número de trechos se refere ao último índice disponível. Os comandos verificam os arquivos canônicos e o SQLite sem atualizar o índice. Essa conferência percorre o acervo e pode demorar em projetos grandes.

`doctor` mostra as versões de Python e SQLite, disponibilidade de FTS5 e Git e a situação do índice. O diagnóstico do índice textual não valida o modelo de embeddings. Um índice pronto aparece como `ready`. Se estiver ausente, desatualizado, incompatível ou corrompido, o comando retorna código 4 com uma ação sugerida. A consulta `stats` permite ver as contagens mesmo quando o índice precisa de reconstrução.

## Teste de ponta a ponta sem rede

Em Linux com systemd de usuário, provisione as dependências e execute a CLI instalada com sockets IP bloqueados.

```sh
uv sync --locked --no-editable --reinstall-package lore
systemd-run --user --pipe --wait --quiet --working-directory="$PWD" \
  -p RestrictAddressFamilies=AF_UNIX --setenv=LORE_TEST_OFFLINE=1 \
  "$PWD/.venv/bin/python" -m pytest -q tests/test_offline.py
```

O teste usa dois repositórios temporários com o mesmo nome e UUID. Ele interrompe uma gravação, repete a captura e compara buscas, fontes e hashes após descartar os índices. A CI usa um namespace de rede isolado no Linux. Executar apenas `pytest` exercita o roteiro sem impor isolamento de rede ao sistema operacional.

## Busca v1 e benchmark local

Na v1, o comando `recall` combina FTS5 e BGE-M3 em CPU. Para instalar as dependências e baixar explicitamente o modelo verificado (cerca de 2,2 GiB), execute na raiz do Lore.

```bash
uv sync --locked --group native
LORE="$PWD/.venv/bin/lore"
MODELS="$HOME/.cache/lore/models"
.venv/bin/python -m benchmarks.artifacts "$MODELS" bge-fp32
"$LORE" benchmark --models "$MODELS" --corpus benchmarks
```

A avaliação padrão usa o ajuste sintético. Em um projeto inicializado com Lore, use as mesmas variáveis para consultar os arquivos locais. A busca não envia dados a um agente.

```bash
"$LORE" recall "Qual é o broker atual?" --models "$MODELS" --json
"$LORE" recall "Qual é o broker atual?" --models "$MODELS" --shared-only
```

A saída JSON identifica o projeto, os IDs entregues, o contexto e o indicador de truncamento. Cada trecho inclui revisão, seção e fontes. A opção `--shared-only` exclui memórias privadas do retorno. O limite padrão é conservador e conta até 2.000 bytes UTF-8, incluindo delimitadores, para respeitar o teto de 2.000 tokens em BPE por bytes. O contexto pode ficar vazio. Verifique nas fontes se o fato pedido está comprovado.

## Daemon em Linux

Use `"$LORE" start --models "$MODELS" --idle 300` no projeto. A primeira consulta carrega o modelo. `"$LORE" recall "fila de pedidos" --models "$MODELS" --daemon` também inicia o serviço sob demanda. Consulte `"$LORE" status` e encerre com `"$LORE" stop`.

Um processo por projeto atende pedidos em série por socket Unix abstrato com verificação do UID. Há até oito posições solicitadas na fila de escuta. A CLI aguarda até 30 segundos na consulta por padrão. Uma inferência já iniciada pode continuar após o prazo. A fila preserva consistência com a trava de registros usada pelas gravações locais. O daemon não aceita comandos de escrita de memórias. Encerre o processo antes de trocar o diretório de modelos.

## Codex em Linux

Instale com `"$LORE" install codex` e revise o comando em `/hooks` antes de confiar nele. O instalador usa `CODEX_HOME` ou `~/.codex`. Para testar separadamente, use `--home` com um diretório temporário. A instalação não autoriza nenhum projeto.

No projeto inicializado, escolha uma permissão para o contexto que poderá sair da máquina com o prompt do Codex.

| Comando | Efeito |
|---|---|
| `"$LORE" agent-access codex shared --models "$MODELS"` | Somente fontes compartilhadas |
| `"$LORE" agent-access codex all --models "$MODELS"` | Inclui fontes privadas |
| `"$LORE" agent-access codex off` | Revoga o acesso do hook |

O hook envia a consulta ao daemon local. Na primeira chamada a carga do modelo pode ultrapassar o prazo. Para aquecer, execute `"$LORE" recall "fila de pedidos" --models "$MODELS" --daemon`. Em falha ou timeout o prompt prossegue sem contexto. A permissão controla o hook. Ela não restringe o acesso de ferramentas de shell executadas com os privilégios do usuário.

Invoque `$historiador` explicitamente no Codex e indique a decisão e sua fonte. A skill usa `lore remember` no PATH para registrar uma memória privada. Quando o sandbox não permitir a gravação, revise a proposta JSON e forneça-a pela entrada padrão de `"$LORE" remember`. O [ensaio com sessões separadas](docs/decisoes/codex.md) registra os limites observados.

Consulte a [instalação gerenciada em Linux](docs/instalacao.md) para atualização, rollback e remoção.

Veja como [consolidar decisões com revisão humana](docs/consolidacao.md).

Veja a [sincronização de memórias compartilhadas com Git](docs/sincronizacao.md).

Consulte o [adaptador MCP local e as permissões](docs/mcp.md).
