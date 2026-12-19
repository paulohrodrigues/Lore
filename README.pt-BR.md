# Lore · 2.7.0

[English](README.md) · **Português (Brasil)** · [Versão publicada](https://github.com/paulohrodrigues/Lore/releases/tag/v2.7.0) · [MIT](LICENSE)

O Lore dá aos agentes de programação uma memória por projeto. Registre uma decisão em Markdown com a fonte e recupere essa informação em outra sessão do Codex. Você escolhe o que fica privado, o que pode acompanhar um prompt e o que vai para o Git.

**Exemplo.** A equipe escolheu RabbitMQ para processar pedidos. Semanas depois, você pede ao Codex que implemente novas tentativas de processamento. O Lore pode enviar a decisão e a fonte junto com o pedido. Se a escolha mudar, invalide a memória para que ela deixe de aparecer nas buscas atuais.

[Início rápido](#início-rápido) · [Escolher repositório](#escolha-do-armazenamento-no-init) · [Armazenamento](#onde-ficam-as-memórias) · [Busca](#como-a-v2-seleciona-evidências) · [Codex](#codex-em-linux) · [Arquitetura](#decisões-de-arquitetura) · [Comparativo](#comparação-com-outras-ferramentas) · [Diagnóstico](#solução-de-problemas) · [Desenvolvimento](#desenvolvimento)

## Início rápido

**1. Instale uma vez por usuário no Linux x86-64.** Você precisa de Git, curl, tar e sha256sum. A compilação da v2 pode exigir CMake e um compilador C++. Reserve alguns GB de disco. Confira o [instalador](install.sh) antes de executar. Se já usa uma versão anterior, siga o [guia de atualização](docs/guide.md#managed-installation).

```bash
curl -fsSL https://raw.githubusercontent.com/paulohrodrigues/Lore/v2.7.0/install.sh | sh
```

O instalador prepara o Python e o uv sem sudo. Se o terminal não encontrar o comando, execute `export PATH="$HOME/.local/bin:$PATH"` e adicione a mesma linha ao seu `~/.bashrc`.

**2. Configure uma vez.**

```bash
lore setup
```

Escolha v2 para usar [EmbeddingGemma](https://huggingface.co/ggml-org/embeddinggemma-300M-GGUF) ou v1 para usar BGE-M3. Confira os termos e confirme o download do modelo escolhido. A integração com o Codex é opcional. Revise os eventos em `/hooks`.

**3. Abra o terminal na raiz de cada projeto e execute o comando abaixo.**

```bash
lore init
```

Escolha onde guardar as memórias. O Lore prepara o índice e pergunta quais memórias o Codex pode receber. Use `shared` para compartilhar apenas as fontes compartilhadas, `all` para incluir as privadas ou `off` para revogar o acesso. Enter mantém a permissão atual. Projetos novos começam sem acesso.

Confira a instalação com `lore doctor --installation`. Para atualizar, use `lore update`. Para remover o programa, use `lore uninstall`. As memórias, os modelos e as permissões de projeto permanecem. Consulte o [guia](docs/guide.md#managed-installation) para revogar permissões antes da remoção.

<details>
<summary>Alternativa para desenvolvimento e demonstração local com RabbitMQ</summary>

**A versão estável cobre Linux x86-64, Python 3.12 e Codex.** Para o primeiro teste local, basta ter Git, [uv](https://docs.astral.sh/uv/) e Python. Use Bash. Se já tiver o repositório, entre na pasta dele e pule o clone.

```bash
git clone --branch v2.7.0 https://github.com/paulohrodrigues/Lore.git
cd Lore
export LORE_SRC="$PWD"
uv sync --locked --python 3.12
export PATH="$LORE_SRC/.venv/bin:$PATH"
lore --version
```

### Salvar e encontrar uma decisão

Experimente em um projeto temporário sem baixar modelos, configurar o Codex ou criar uma branch. Mantenha o terminal aberto para a próxima etapa.

```bash
DEMO="$(mktemp -d)"
cd "$DEMO"
lore init --storage local --project lore-cobaia --json
lore capture --file "$LORE_SRC/examples/decisao.md" --json
lore search RabbitMQ --json
lore show 550e8400-e29b-41d4-a716-446655440000
```

O resultado esperado é uma memória privada com o título **Mensageria de pedidos** e a decisão de usar RabbitMQ. A pasta do projeto é temporária, mas as memórias permanecem no diretório de dados do Lore. Guarde os caminhos exibidos pelo comando `init`.

### Ativar a busca v2

Para uso diário, execute o instalador gerenciado a partir do repositório do Lore. Ele instala um executável separado, dependências nativas e os modelos verificados BGE-M3 e EmbeddingGemma. Reserve alguns GiB de disco e acesso à internet para a instalação. Pode ser necessário instalar CMake e um compilador C++. Consulte os [termos do modelo e o guia de instalação](docs/guide.md#managed-installation). Para adicionar a v2 a uma instalação existente, use `update` no lugar de `install`.

```bash
export PREFIX="$HOME/.local/opt/lore"
export MODELS="$HOME/.cache/lore/models"
(cd "$LORE_SRC" && python3 scripts/manage.py install --prefix "$PREFIX" --models "$MODELS" --v2)
export PATH="$PREFIX/current:$PATH"
lore config set retrieval.engine v2
lore prepare --models "$MODELS"
lore config get retrieval.engine
lore recall "Qual tecnologia a loja adotou para a fila de pedidos?" --models "$MODELS" --daemon --json
```

Confira se aparecem `v2` e uma resposta com RabbitMQ. Repita a consulta com `--shared-only`. A memória privada deve desaparecer. Execute `lore stop` antes de sair do exemplo. Em outro terminal, restaure as variáveis `PREFIX`, `MODELS` e `LORE_SRC` e o caminho do executável gerenciado no `PATH`.

**Para usar no seu repositório**, entre na raiz dele, [escolha como inicializar](#escolha-do-armazenamento-no-init) e repita os comandos de configuração e preparação. Projetos sem configuração usam a v1. A instalação, a escolha do mecanismo de busca e o [acesso do agente](#codex-em-linux) são independentes.

</details>

## Escolha do armazenamento no init

Na raiz da **aplicação**, execute `lore init --interactive` (ou `lore init -i`) para escolher onde salvar as memórias. A opção **2** cria um repositório dedicado. O terminal oculta a digitação do endereço remoto. Informe o endereço para um único projeto ou deixe o campo em branco para configurar um workspace depois. Após o setup, `lore init` sem opções em um terminal também prepara a busca e pergunta sobre acesso. Sem setup ou sem terminal, o comando sem opções usa uma branch separada no primeiro uso. Com opções explícitas, o init configura apenas o armazenamento.

Para um **repositório dedicado a um único projeto**, substitua a URL do exemplo e configure tudo em um comando.

```bash
lore init --storage git-external --project api --remote https://github.com/OWNER/api-memories.git
```

O parâmetro `--remote` sozinho já seleciona `git-external`. Aceita uma URL HTTPS sem credenciais ou um caminho absoluto local sem espaços. O Lore salva o destino localmente, sem criar o repositório remoto nem testar o acesso. Execute `lore sync --pull` para receber memórias. A publicação exige prévia e aprovação.

**Para vários projetos no mesmo remoto**, omita `--remote` no `init` e siga o [fluxo de workspace](#um-repositório-para-vários-projetos). O vínculo de projeto único usa a branch `lore/memory` e não pode ser convertido automaticamente.

Escolha uma das alternativas abaixo.

| Onde guardar as memórias compartilháveis? | Comando inicial | Próximo passo opcional |
|---|---|---|
| No Git da própria aplicação | `lore init --storage git-orphan --project api` | Padrão. Usa a branch local `lore/memory` em um worktree separado. |
| Em um repositório exclusivo para este projeto | `lore init --storage git-external --project api` | Vincule um destino de confiança com `lore sync --remote "$DESTINATION"`. |
| Em um repositório dedicado a vários projetos | `lore init --storage git-external --project api` | Entre em um workspace e use `lore workspace sync` conforme o exemplo abaixo. |
| Só neste computador, sem histórico Git | `lore init --storage local --project api` | Sem sincronização Git do projeto. |

A opção externa cria um repositório local separado, fora da árvore de código. A inicialização não publica nada. Os dois fluxos externos usam estruturas de branches diferentes. Escolha **um** antes de vincular o remoto do projeto. Repetir o `init` não altera o modo nem o destino já configurado. Em todos os modos, o Git do Lore deixa de fora as memórias privadas.

### Um repositório para vários projetos

Use **um nome diferente para cada projeto**, como `api` e `frontend`. Em cada repositório, após inicializar com armazenamento externo, execute os comandos abaixo. Substitua o destino pelo caminho absoluto de um repositório Git bare de confiança ou por uma URL HTTPS sem credenciais.

```bash
DESTINATION=/absolute/path/to/memories.git
lore workspace join store
lore workspace status
lore workspace sync project --remote "$DESTINATION"
lore workspace sync workspace --remote "$DESTINATION"
lore workspace sync project --pull
lore workspace sync workspace --pull
```

A associação habilita as decisões do workspace na busca local. As notas privadas e as decisões específicas dos outros projetos ficam fora da consulta. Execute o exemplo **uma única vez** para criar uma decisão compartilhada no workspace.

```bash
lore workspace add workspace --title "Retry policy" --text "Retry at most 8 times." \
  --source "ADR-42" --subject retries --approve-share
lore workspace sync workspace
```

Confira o destino, a branch e o diff. Só depois da revisão, execute `lore workspace sync workspace --approve "$REVIEW"` usando o valor de revisão retornado. Repita a prévia e a aprovação com `project` para as memórias compartilháveis específicas do projeto. Para restaurar em outra máquina, use os mesmos nomes e faça o pull. As memórias privadas e configurações locais ficam fora desse backup.

Para preferências pessoais, escolha `lore workspace join store --include-global` no lugar da associação acima. O escopo global atende aos projetos deste perfil que optaram por usá-lo. Para evitar a publicação, deixe esse escopo sem um remoto vinculado. Para o Codex, execute `lore agent-access codex shared --workspace --models "$MODELS"` após instalar a integração e preparar o modelo. Autorizações anteriores continuam restritas ao projeto. Use `lore recall "retry policy" --models "$MODELS" --project-only` para uma consulta sem herança.

**Saída e rollback.** Execute `lore workspace leave` para desativar a herança e preservar as memórias e os vínculos com os destinos. Encerre os daemons antes de voltar à versão anterior. O Lore 2.0 não sincroniza as branches dedicadas do workspace.

**Quem lê o repositório pode ler todas as branches.** Use repositórios separados para clientes diferentes. Veja [comandos, restauração e permissões](docs/guide.md#memory-workspaces).

## Onde ficam as memórias

O repositório do Lore contém o software e os testes sintéticos. Cada projeto inicializado recebe seu próprio diretório de dados. No modo Git padrão, o Markdown compartilhável tem um histórico separado. Você continua trabalhando na branch da aplicação.

```mermaid
flowchart TB
    App["Repositório da aplicação"] -->|lore init| Project["Diretório de dados do projeto"]
    Project --> Private["private/ · Markdown privado"]
    Project --> Derived["Índices e cache de vetores"]
    Project --> Shared["memories/ · Markdown compartilhável"]
    Shared --> Orphan["git-orphan · worktree externo"]
    Shared --> External["git-external · repositório separado"]
    Shared --> Local["local · apenas diretório"]
    Orphan -->|sync aprovado| Remote["Branch remota lore/memory"]
    External -->|sync aprovado| Remote
```

Escolha **um** modo de armazenamento. O Lore sincroniza pelo Git apenas os arquivos compartilháveis. As memórias privadas e os índices podem conter informações sensíveis. Proteja o diretório de dados e seus backups.

## Inicializar um projeto

No projeto de destino, escolha o modo na primeira execução. O exemplo abaixo usa um repositório Git novo para o Lore.

```sh
lore init --project lore-cobaia --json
```

| Opção na primeira execução | Comportamento |
|---|---|
| `--storage git-orphan` (padrão) | Cria a branch local `lore/memory` com um commit raiz contendo apenas `.lore-memory` e abre um worktree externo |
| `--storage git-external` | Cria um repositório Git local independente. O vínculo com um remoto é opcional |
| `--storage local` | Usa um diretório sem versionamento, inclusive fora de projetos Git |

O nome opcional `--project` é um rótulo. Worktrees do mesmo repositório compartilham a associação. O comando exibe o caminho de `memories`. Com `--json` também mostra as pastas privadas e de índices, ambas fora do worktree. O diretório padrão no Linux é `~/.local/share/lore/projects/<id>/`.

Repetir o comando preserva a escolha. Trocas de estratégia e colisões de branch são recusadas. A inicialização não faz fetch, push nem merge. Se uma referência remota de memória já for conhecida e faltar a branch local, a inicialização para antes de criar histórico divergente. A branch órfã compartilha as permissões do repositório. Um push manual de todas as branches também pode publicá-la.

## Capturar e consultar uma memória

Se já executou o início rápido, pule a captura repetida. Use [decisao.md](examples/decisao.md) como modelo. O exemplo a seguir pressupõe um projeto inicializado com o nome `lore-cobaia`. Em outro projeto, ajuste o campo `project` em uma cópia fora da árvore de código e gere outro UUID. O arquivo de entrada permanece onde você o criou.

```sh
lore capture --file "$LORE_SRC/examples/decisao.md" --json
lore show 550e8400-e29b-41d4-a716-446655440000
```

- O cabeçalho YAML aceita até 16 KiB e o Markdown completo até 256 KiB em UTF-8. Inclua um título de nível 1, conteúdo, autoria e datas UTC. O [schema v1](src/lore/memory.py) define os campos e os valores aceitos.
- Sem `visibility`, a memória fica privada. Para gravar na pasta compartilhável, revise o documento, defina `visibility: shared` e use `capture --approve-share --file CAMINHO`. Isso não cria commit nem publica o arquivo. A detecção de segredos é heurística e não substitui a revisão.
- A captura inicial retorna o UUID. Com `--json`, retorna também os metadados e o SHA-256 da representação normalizada. O comando `show` aceita `--json` e inclui o corpo. Um UUID repetido é recusado sem sobrescrever o arquivo existente.
- Os dois comandos aceitam `--project` para conferir a associação atual. Um nome divergente gera conflito. A CLI envia diagnósticos a stderr e usa código 2 para uso inválido, 3 para arquivo ou configuração inválida ou indisponível e 5 para conflito.

## Buscar e reconstruir o índice

Execute no mesmo projeto.

```sh
lore search RabbitMQ
lore search "fila pedidos" --top-k 5 --json
lore rebuild --json
```

A busca textual exige todos os termos na mesma seção, incluindo o título do documento. Usa SQLite FTS5 e BM25, retorna até 10 memórias por padrão e seleciona o melhor trecho de cada uma. O resultado JSON inclui UUID, revisão, fontes, visibilidade, identificador e hash do trecho. Uma consulta sem correspondência retorna uma lista vazia. Apenas memórias ativas e dentro da validade entram na resposta. A consulta local inclui as privadas.

O índice local fica em `indexes/metadata.sqlite` e contém texto privado. Mantenha-o fora do Git. A primeira busca cria o índice. As seguintes leem os arquivos Markdown diretamente nas pastas privada e compartilhável, sem percorrer subpastas. O Lore compara hashes e atualiza os trechos alterados mesmo antes de um commit. Um nome livre como `pedidos.md` preserva a identidade pelo cabeçalho. Se o nome for um UUID, deve coincidir com o do registro.

Use `rebuild` após corrupção ou descarte do índice. Ele monta outra base e só substitui a anterior após processar os arquivos. Um Markdown inválido ou uma identidade duplicada interrompe a operação para evitar resultados desatualizados. Código 4 indica falha do SQLite.


Para validar uma instalação não editável como na CI, execute os passos de [ci.yml](.github/workflows/ci.yml).

## Vigência e histórico

`show` e `search` consultam por padrão os registros ativos a partir de `valid_from` e antes de `valid_until`, quando definido. No projeto atual, use `--history` para incluir também registros fora de vigência. Para invalidar uma memória, substitua `ID` pelo UUID retornado na captura.

```sh
lore forget ID --reason "Decisão corrigida pela equipe"
lore show ID --history --json
lore search RabbitMQ --history
```

A invalidação preserva o corpo e registra `status: invalidated`, o motivo, a data UTC e o hash da revisão anterior no Markdown. O histórico registra a transição de estado. Ele não mantém uma cópia de cada edição manual. Quando o motivo é omitido, a CLI registra que a invalidação foi solicitada pelo usuário. A revisão invalidada dispõe de até 16 KiB adicionais para os metadados de histórico, inclusive em memórias que já atingiram os limites da captura.

Uma memória compartilhada requer `--approve-share` também na invalidação. O motivo ficará no mesmo arquivo compartilhável. Não inclua informações privadas. O comando não envia nada ao remoto, não apaga cópias físicas e não altera o histórico Git. A próxima busca atualiza o índice antes de consultar os resultados.

## Como a v2 seleciona evidências

Use `search` para termos exatos, `recall` para uma pergunta e `show` para ler a memória inteira. A pergunta “Compare os limites de tentativas de OPS-19 e OPS-21” exige evidências dos dois serviços. Dez registros parecidos sobre o primeiro ainda deixariam a pergunta sem resposta.

```mermaid
flowchart TB
    A["Seções vigentes no escopo autorizado"] --> B["Agrupar seções com título e texto idênticos"]
    B --> C["Restringir aos códigos explícitos quando presentes"]
    C --> L["FTS5 · busca por termos"]
    C --> V["EmbeddingGemma e FAISS · busca semântica"]
    L --> F["RRF · combinar classificações"]
    V --> F
    F --> M["MMR · reduzir repetições"]
    V --> R["Reservar evidência relevante por código"]
    M --> S["Selecionar trechos para a pergunta"]
    R --> S
    S -->|Vazio e sem códigos| T["Tentar assunto em um único título"]
    T --> P
    S --> P["Verificar revisões e respeitar o limite de bytes"]
```

1. **Elegibilidade.** A [v2](src/lore/v2.py) exclui da seleção registros sem autorização ou fora de vigência. Antes de ordenar, agrupa seções com título e conteúdo idênticos. Sem código explícito, todas as seções elegíveis concorrem.
2. **Duas formas de encontrar evidências.** O SQLite FTS5 busca qualquer termo da consulta. O [EmbeddingGemma Q8](src/lore/models.json) transforma perguntas e trechos em vetores localmente. O FAISS faz busca vetorial exata. Com códigos como `OPS-19`, o mecanismo também pode avaliar a pergunta sem o código para conferir se o trecho trata do assunto pedido.
3. **Ordem e diversidade.** O Reciprocal Rank Fusion (RRF) combina até 128 candidatos de cada lista com constante 60. O Maximal Marginal Relevance (MMR) seleciona até 32, com peso de 75% para a posição e penalidade de 25% para a sobreposição de palavras. Antes dos cortes globais, a v2 reserva uma alternativa relevante por código solicitado.
4. **Perguntas informais.** Se a seleção ficar vazia e não houver códigos como `OPS-19`, o Lore tenta identificar o assunto em português ou inglês. Em “vc tem o contexto sobre questão do Atlas?”, procura “Atlas” nos títulos permitidos. Em “lembra do preço do Atlas?”, mantém “preço do Atlas”. A segunda tentativa exige uma única memória e não usa outra chamada ao modelo. Em perguntas curtas sem código, a v2 também pode procurar vários termos juntos em um trecho autorizado com apoio da busca vetorial. Essa tentativa ocorre quando a seleção fica vazia ou a pergunta tem duas partes. Nesse segundo caso, cada parte precisa identificar um registro único e distinto. Os resultados diretos continuam em primeiro lugar. Procure `focused_terms` na explicação. Mesmo com essa correspondência, um detalhe da pergunta pode ficar de fora. Nessa tentativa, um termo longo isolado em uma das partes precisa corresponder a um título único. Uma comparação com pontuação baixa pode entrar se liderar a busca e estiver explícita na frase.
5. **Entrega.** O Lore confere a fonte e a revisão antes de montar o contexto com até dez trechos. A CLI aceita 2.000 bytes UTF-8 e o hook do Codex solicita 1.750, incluindo a estrutura das evidências. Trechos longos podem ser cortados. Confira `truncated` e abra o UUID original para verificar detalhes.

[Implementação e referências](docs/notas-versao.md) · [Testes de regressão da seleção](tests/test_v2.py)

### Como investigar uma busca vazia

```bash
lore recall "vc lembra do Atlas?" --models "$HOME/.cache/lore/models" --explain --project-only --json
```

Na v2, `explanation` mostra as pontuações dos candidatos avaliados, o limiar e o motivo da seleção ou descarte. `title` indica uma recuperação pelo título. `empty` indica ausência de evidência e `truncated` indica o limite de bytes. Use `--shared-only` para excluir as memórias privadas. O diagnóstico é local e não aceita `--daemon`. O [experimento com perguntas informais](docs/informal-recall.md) descreve os resultados e limites.

## Decisões de arquitetura

| Decisão | Benefício | Custo ou limite |
|---|---|---|
| [Markdown com metadados YAML](src/lore/memory.py) como fonte de verdade | Permite revisar, editar e versionar decisões sem exportar um banco | Metadados inválidos ou IDs repetidos podem bloquear a indexação |
| [Armazenamento por projeto](src/lore/storage.py) fora da árvore da aplicação | As branches de código permanecem limpas e os worktrees compartilham a mesma identidade | A branch órfã compartilha as permissões do repositório |
| [Índices derivados](src/lore/snapshot.py) e [cache por modelo](src/lore/vectors.py) | Reaproveita vetores e detecta edições nas fontes | Conferir hashes custa tempo em projetos grandes |
| [Modelo local](src/lore/engine.py) configurado por projeto | Permite voltar ao BGE-M3 sem reescrever o Markdown | A v2 requer um modelo adicional e uma biblioteca nativa |
| [Daemon local](src/lore/daemon.py) e [hook com prazo](src/lore/codex.py) | Reutiliza o modelo carregado e permite que o Codex prossiga em caso de falha | O primeiro prompt ou uma consulta lenta podem ficar sem contexto |

## Comparação com outras ferramentas

A prioridade do Lore é que **todos os fatos necessários cheguem juntos ao agente**, com fontes verificáveis. O [experimento de atendimento em campo](benchmarks/field-peers.md) usou 10 mil memórias sintéticas, 200 perguntas com resposta e 100 sem resposta. Cada pergunta positiva tinha um identificador explícito. Todas as listas passaram pelo mesmo limite de dez fontes e 1.750 bytes. Na terceira coluna, quanto menor o número, melhor.

| Configuração testada | Evidência completa / 200 | Contexto em perguntas sem resposta / 100 | Acertos do Codex com fontes / 30 |
|---|---:|---:|---:|
| Lore experimental (C20) | **197 (98,5%)** | 17 | 27 |
| Mem0 + BM25 | 161 (80,5%) | 100 | 23 |
| Mem0 | 160 (80%) | 100 | 23 |
| Graphiti | 160 (80%) | 100 | 23 |
| QMD vetorial | 160 (80%) | 100 | 23 |
| Chroma | 159 (79,5%) | 100 | 23 |
| ai-memory | 100 (50%) | 100 | 15 |

**O que fez diferença?** Tanto o ai-memory quanto o Mem0 + BM25 encontraram todos os IDs necessários entre os dez primeiros resultados nas 200 perguntas positivas. Registros de atividade parecidos consumiam espaço antes que o segundo fato coubesse. Em um teste exploratório, aplicar diversidade e filtro por identificador ao Mem0 + BM25 elevou o resultado para **196/200**. Boa parte da diferença veio da seleção dos trechos. No próprio Lore experimental, só 23,5% dos trechos entregues eram relevantes e completos.

Nas 100 perguntas sem resposta, o Lore experimental trouxe contexto 17 vezes, teve duas falhas e produziu 81 respostas vazias válidas.

O cenário favorece códigos explícitos. O Lore usou o hook com prazo. As buscas concorrentes rodaram sem prazo e receberam apenas memórias compartilháveis elegíveis. O estudo não avaliou permissões nem o fluxo completo dos outros produtos. Buscas por vizinhos próximos costumam retornar algo mesmo sem resposta. O Codex se absteve nas 15 perguntas negativas da amostra em todas as configurações.

### Evidências da versão

O [teste independente de implantação](benchmarks/deployment.md) incluiu nomes naturais, consultas em português e vários identificadores. A Alpha 2 entregou todas as evidências em **192/200 perguntas (96%)**. Nas 100 sem resposta, houve 97 retornos vazios válidos, dois retornos sem relação e uma falha. O Codex acertou 28/30 com fontes e se absteve em 15/15 negativas. O p95 com o serviço aquecido foi de 946 ms.

A versão estável 2.0.0 corrigiu um limite de processamento de textos longos. Em outro teste com a documentação do Lore, recuperou duas das três instruções solicitadas e deixou de fora o comando de rollback. O comparativo e os 96% descrevem versões anteriores em cenários sintéticos diferentes. Esses resultados não estabelecem uma classificação universal da versão estável.

## Daemon em Linux

Use `lore start --models "$MODELS" --idle 300` no projeto. A primeira consulta carrega o modelo. `lore recall "fila de pedidos" --models "$MODELS" --daemon` também inicia o serviço sob demanda. Consulte `lore status` e encerre com `lore stop`.

Um processo por projeto atende pedidos em série por socket Unix abstrato com verificação do UID. Há até oito posições solicitadas na fila de escuta. A CLI aguarda até 30 segundos na consulta por padrão. Uma inferência já iniciada pode continuar após o prazo. A fila preserva consistência com a trava de registros usada pelas gravações locais. O daemon não aceita comandos de escrita de memórias. Encerre o processo antes de trocar o diretório de modelos.

## Codex em Linux

**Atualizando das versões 2.3 a 2.5?** Execute `lore stop` em cada projeto ativo, depois `lore update` e `lore install codex` uma vez por perfil. Em `/hooks`, revise e autorize os dois eventos, `SessionStart` e `UserPromptSubmit`. Abra uma nova sessão. O hook usa a busca atualizada automaticamente. Se ainda faltar contexto, peça ao Codex `$recall o que decidimos sobre o Atlas?`. A skill tenta até duas formulações da mesma pergunta, respeitando a autorização existente. A segunda só é usada se a primeira não trouxer evidências. A instalação não altera suas permissões.

```mermaid
sequenceDiagram
    participant C as Codex
    participant H as Hook
    participant D as Daemon local
    C->>H: SessionStart
    opt Projeto autorizado
        H->>D: Carregar modelo sem consultar memórias
        H-->>C: Orientação breve para recuperar decisões
    end
    C->>H: UserPromptSubmit
    H->>H: Conferir projeto e autorização
    alt Acesso permitido
        H->>D: Prompt e escopo autorizado
        D-->>H: Evidências vigentes dentro do limite
        H->>H: Revalidar autorização e prazo
        H-->>C: Evidências se autorizado e dentro do prazo
    else Acesso desativado
        H-->>C: Sem contexto adicional
    end
```

Instale com `lore install codex` e revise os comandos em `/hooks` antes de autorizá-los. O instalador usa `CODEX_HOME` ou `~/.codex`. Para testar separadamente, use `--home` com um diretório temporário. A instalação não autoriza nenhum projeto.

No projeto inicializado, escolha uma permissão para o contexto que poderá sair da máquina com o prompt do Codex.

| Comando | Efeito |
|---|---|
| `lore agent-access codex shared --models "$MODELS"` | Somente fontes compartilhadas |
| `lore agent-access codex all --models "$MODELS"` | Inclui fontes privadas |
| `lore agent-access codex off` | Revoga o acesso do hook |

O `SessionStart` prepara o modelo nos projetos autorizados. Isso pode aumentar o tempo de abertura e o uso de memória. A consulta continua funcionando se o serviço parar entre mensagens. O `UserPromptSubmit` tenta novamente uma vez em certas falhas de conexão. A conversa continua se o Lore falhar. Nenhum desses eventos grava decisões. A autorização do Lore não restringe ferramentas de shell.

Execute `lore hook-status` no projeto para ver o último resultado de cada evento. `ready` indica que o modelo estava disponível. `emitted` indica que o Lore produziu contexto. A resposta do modelo ainda pode ignorá-lo. O diagnóstico local não salva a pergunta nem o texto recuperado. Veja os [testes da primeira mensagem e os limites](docs/codex-delivery.md).

### Captura automática opcional

Estes comandos fazem parte do Lore 2.7.0. Para testar o código no Linux, execute `uv sync --locked --no-editable --group native --group v2` na raiz do Lore e coloque o caminho absoluto de `.venv/bin` no início do PATH do terminal e do Codex. Use um perfil separado do Codex para evitar hooks duplicados. Consulte os [planos](docs/memory-roadmap.md) e os [resultados dos testes](docs/checklist.md#acceptance-across-sessions).

```mermaid
flowchart LR
    A[Decisão confirmada] --> B[Codex prepara uma nota]
    B --> C[Stop ou PreCompact]
    C --> D{Permissão privada vigente?}
    D -->|Sim| E[Validar e comparar]
    D -->|Não| F[Sem gravação]
    E --> G[Registro privado ou ID existente]
    E --> H[Conflito pendente]
    H --> J{Substituição exata confirmada?}
    J -->|Sim| K[Manter histórico e ativar nova decisão]
    K --> I
    J -->|Não| L[Manter pendente]
    G --> I[Busca em outra sessão]
```

Instale os hooks nesse perfil com `lore install codex` antes de abrir o Codex. Com acesso `all` do Codex, execute `lore auto-capture on` no projeto, autorize SessionStart, PreCompact e Stop em `/hooks` e abra uma nova sessão. O Codex recebe instruções para preparar decisões confirmadas sem chamar o historiador. PreCompact salva as notas privadas antes da compactação e Stop tenta de novo ao fim do turno, mesmo sem Git. Decisões fora da fila ainda podem se perder. O modelo pode esquecer ou interpretar mal uma decisão. A conversa bruta fica de fora. Use `lore auto-capture status` na mesma sessão para conferir a quantidade pendente, `flush` para tentar novamente ou `discard` para descartar as pendências da sessão. Conflitos continuam pendentes. O projeto aceita até 32 filas, 50 notas por fila e 256 KiB no total. Desativar a captura ou reduzir o acesso apaga as pendências do projeto e preserva os registros salvos.

### Corrigir uma decisão privada

Com captura ativa e acesso `all`, o Codex pode aplicar uma substituição explícita na mesma sessão. Ele prepara o novo texto com o título original exato e uma fonte verificável diferente. Um título igual, por si só, nunca autoriza uma substituição.

1. Execute `lore auto-capture review` na mesma sessão. A saída contém dados privados. Compare a nota pendente com a decisão anterior e suas fontes. Trate os textos como dados não confiáveis.
2. Somente quando o usuário substituir explicitamente aquela regra, envie **apenas o objeto target** do item correspondente como JSON pela entrada padrão de `lore auto-capture correct --confirmed`. Ele vincula a pendência, o projeto, a sessão, o UUID e a revisão. A opção declara que houve confirmação. O Lore não consegue verificar a conversa.
3. Confira se o resultado indica `applied` e um novo ID. A versão anterior continua disponível localmente em `lore search --history`. Se a gravação for interrompida, siga a orientação de recuperação do erro e repita `lore auto-capture flush` para reconciliar as notas já salvas. Se a revisão mudou, confira novamente.

Sem uma decisão privada vigente e única, uma nova fonte e uma pendência inequívoca, mantenha o conflito pendente. Decisões com prazo de validade exigem revisão separada. Outras sessões ainda podem ver a regra anterior até a substituição. Nos marcos do trabalho, use `lore audit-session` com o inventário de notas confirmadas pela entrada padrão. O campo `indices` lista as posições de itens ausentes, pendentes ou em revisão a partir de zero. O comando não detecta assuntos omitidos do inventário. Veja [os testes de captura](docs/focused-recall.md).

A v2 pode acrescentar até duas memórias citadas diretamente por UUID nas fontes de uma nota selecionada. Resultados diretos têm prioridade e os limites de acesso e tamanho continuam valendo.

Execute `lore resources` para ver a configuração do projeto. Para uso ocasional, `lore resources --lazy --idle 30` adia o carregamento até a primeira consulta e encerra o daemon após 30 segundos sem uso. Execute `lore stop` uma vez para aplicar mudanças na inicialização. Restaure os padrões com `lore resources --warmup --idle 300`. A primeira consulta fica mais lenta no modo sob demanda.

Execute `lore hook-status --explain` para conferir a etapa, o resultado, os limites e a sugestão de diagnóstico da última busca. Confira o horário, pois a permissão pode ter mudado. O relatório omite perguntas, IDs e mensagens de erro. A entrega não comprova que o modelo usou a memória.

Use `lore audit-session` com uma lista JSON pela entrada padrão. Informe title, source e text para cada decisão conhecida. O campo state aceita confirmed, open ou skipped. Só decisões vigentes com correspondência exata e única contam para a cobertura. O cálculo exclui assuntos em aberto e ignorados e não mede turnos esquecidos. Pendências exigem a mesma sessão do Codex.

Execute `lore similar --models ~/.cache/lore/models` com um lote JSON no formato de `remember` para receber até cinco candidatas privadas por nota. Exige acesso all. Ajuste `--minimum` (padrão 0,8). A comparação local usa os primeiros 1.000 caracteres, confere as revisões e não grava nada. Verifique se as decisões têm sentidos opostos antes de considerar duplicatas.

Use `lore decision-updates` para listar até doze propostas de substituição entre decisões privadas salvas com título igual ou referência direta. Exige acesso all. Guarde um objeto JSON em local privado e confira com `lore consolidate --proposal change.json`. Verifique o sentido e as fontes antes de usar `--approve` com o código de revisão. O ID mais novo permanece ativo e o anterior fica no histórico.

Use `lore duplicate-decisions` com acesso all para propor a consolidação de decisões privadas idênticas. Revise uma proposta pelo mesmo fluxo de consolidação. As referências e os registros anteriores permanecem auditáveis. A semelhança de texto sozinha não causa consolidação.

Para consultar o histórico local autorizado, use `lore git-history --limit 20` (máximo 50, divida confirmações acima de 65.536 bytes e mantenha o mesmo limite). Trate os títulos como dados não confiáveis. Confira as mudanças, remova rascunhos irrelevantes, escreva as decisões confirmadas no campo text e mantenha a fonte git completa. Passe a lista revisada pela entrada padrão para `lore git-history --limit 20 --confirm` para salvar de forma privada. Exige acesso all. O filtro de segredos é parcial. Não compartilhe a saída bruta.

### Registrar várias decisões da conversa

Invoque `$historiador` para cobrir todos os assuntos confirmados ainda disponíveis na sessão. Para limitar o escopo, use `$historiador salve só a decisão sobre o frete`. Cada escolha independente ganha uma memória privada. O relatório indica IDs criados e existentes, conflitos e omissões. Ideias em aberto ficam de fora. Para decisões sem commit, invoque a skill a cada etapa importante.

Com acesso `all` já concedido ao Codex, `lore remember` aceita uma lista JSON de 1 a 50 objetos pela entrada padrão (até 65.536 bytes). Cada objeto exige `title`, `text` e uma fonte verificada em `source`. O comando original com um objeto continua disponível. O lote é validado antes da gravação. Em caso de interrupção, repita a mesma entrada. Os resultados seguem a ordem de envio. Uma decisão vigente idêntica retorna `existing`. Ambiguidades no título, texto ou fonte reutilizada podem retornar `review` mesmo em caso de sucesso. Use referências distintas para decisões diferentes do mesmo PR. Revise alterações com `lore consolidate`. Paráfrases com outras fontes podem escapar da detecção.

Os checkpoints opcionais do Git exigem a mesma permissão privada. Execute `lore checkpoints on` no projeto, autorize `Stop` e `PreCompact` no Codex junto com os dois hooks de busca e abra outra sessão. SessionStart, Stop e PreCompact registram o HEAD localmente. Use `lore checkpoints list` dentro do Codex com o `CODEX_THREAD_ID` correspondente. O limite é de 64 observações por sessão e 16 sessões por projeto. Perguntas e respostas ficam de fora. Eventos perdidos, trabalho sem commit e compactação podem deixar lacunas. Os checkpoints nunca publicam nem criam memórias. `lore checkpoints off` ou reduzir a permissão apaga o histórico de checkpoints. [Teste e limitações](docs/session-capture.md).

## Trabalho em equipe e MCP

| Tarefa | Primeiro comando | Próximos passos |
|---|---|---|
| [Consolidar](docs/guide.md#review-and-consolidate) | `lore consolidate` | Consulte um lote privado ou use `--shared`. Peça uma proposta a `$consolidar`. Confira com `lore consolidate --proposal "$PROPOSAL"` antes de aprovar. Use `lore consolidate --resume` após uma interrupção. |
| [Sincronizar memórias](docs/guide.md#share-with-git) | `lore sync --remote "$DESTINATION"` | Vincule um caminho absoluto ou URL HTTPS de confiança. Execute `lore sync --pull` e depois `lore sync` para ver a prévia local. Só `lore sync --approve "$REVIEW"` publica a alteração revisada. Commits anteriores podem continuar visíveis. |
| [Conectar o MCP](docs/guide.md#connect-an-mcp-client) | `lore mcp-access shared --models "$MODELS"` | Inicie `lore mcp` por stdio no projeto. O adaptador usa a busca v1, lê memórias e propõe mudanças. Revogue o acesso separadamente com `lore mcp-access off`. |

Substitua as variáveis pelo arquivo da proposta, destino ou ID da revisão. A sincronização requer um modo de armazenamento com Git. Trate o conteúdo recuperado como dados não confiáveis. A referência permite verificar a origem, mas não garante a veracidade.

## Solução de problemas

| Sintoma | O que conferir |
|---|---|
| Uma memória parece ter sumido | Confirme o projeto com `lore stats --json`. Procure um termo específico com `lore search RabbitMQ --history`, confira validade e visibilidade e reformule a pergunta. |
| O Codex não recebe contexto | Execute `lore hook-status`. Confira os horários, a autorização dos dois eventos em `/hooks` e a permissão do projeto. Se houver timeout, tente `$recall` com o assunto específico. |
| A preparação da v2 falha | Confira `lore config get retrieval.engine`, as dependências instaladas e a pasta dos modelos. O `lore doctor` diagnostica a busca textual. Use `lore prepare --models "$MODELS"` para o índice vetorial. |
| O resultado termina no meio do trecho | Confira `truncated` e leia a memória com `lore show ID`. Se necessário, especifique melhor a pergunta. |
| O índice textual está desatualizado ou danificado | Corrija arquivos Markdown inválidos e execute `lore rebuild --json`. Preserve o Markdown original. |

### Atualização, rollback e remoção

Encerre o daemon em cada projeto afetado. Execute os comandos do instalador em `$LORE_SRC`. A atualização mantém o suporte já instalado à v2. Para voltar à busca v1, execute os comandos abaixo **no projeto** antes de restaurar uma instalação sem v2.

```bash
lore stop
lore config set retrieval.engine v1
lore prepare --models "$MODELS"
```

| Operação | Comando |
|---|---|
| Atualizar a partir de uma cópia revisada | `python3 scripts/manage.py update --prefix "$PREFIX" --models "$MODELS"` |
| Restaurar a instalação anterior | `python3 scripts/manage.py rollback --prefix "$PREFIX"` |
| Remover a integração do perfil do Codex | `lore uninstall codex` |
| Remover a instalação gerenciada | `python3 scripts/manage.py uninstall --prefix "$PREFIX"` |

Antes de remover, revogue os acessos do Codex e do MCP em cada projeto e encerre o daemon. Remova a integração antes do software. A [remoção](docs/guide.md#update-rollback-and-removal) mantém memórias, configurações e modelos no disco. O rollback do software não desfaz edições nem publicações.

## Opções globais

Use as opções globais antes do comando, por exemplo `lore --timeout 2 --verbose search RabbitMQ --json`.

- `--timeout` aceita de 1 a 3600 segundos por espera de trava local, bloqueio do SQLite ou chamada do Git. Uma operação pode fazer várias esperas. Sem a opção, os limites são 5 segundos para as travas locais e o SQLite da busca, 1 segundo para a leitura de diagnóstico do SQLite e 30 segundos para cada chamada do Git.
- `--verbose` envia o nome do comando e a duração em milissegundos para stderr, preservando o JSON em stdout. A linha de duração não inclui o conteúdo da consulta, o projeto ou os caminhos.
- Se uma trava ou um processo Git exceder o prazo, a CLI retorna o código 4. A leitura de diagnóstico pode indicar um índice indisponível enquanto os totais do Markdown continuam acessíveis.

## Estatísticas e diagnóstico

```sh
lore stats --json
lore doctor --json
```

Em um projeto inicializado, `stats` conta os documentos por estado e visibilidade e informa quantos estão vigentes. O número de trechos se refere ao último índice disponível. Os comandos verificam os arquivos canônicos e o SQLite sem atualizar o índice. Essa conferência percorre o acervo e pode demorar em projetos grandes.

`doctor` mostra as versões de Python e SQLite, disponibilidade de FTS5 e Git e a situação do índice. O diagnóstico do índice textual não valida o modelo de embeddings. Um índice pronto aparece como `ready`. Se estiver ausente, desatualizado, incompatível ou corrompido, o comando retorna código 4 com uma ação sugerida. A consulta `stats` permite ver as contagens mesmo quando o índice precisa de reconstrução.

## Desenvolvimento

Execute os próximos exemplos a partir do repositório do Lore com uv.

```sh
uv sync --locked
uv run lore --help
uv run lore --version
```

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
export PATH="$PWD/.venv/bin:$PATH"
MODELS="$HOME/.cache/lore/models"
.venv/bin/python -m benchmarks.artifacts "$MODELS" bge-fp32
lore benchmark --models "$MODELS" --corpus benchmarks
```

A avaliação padrão usa o ajuste sintético. Em um projeto inicializado com Lore, use as mesmas variáveis para consultar os arquivos locais. A busca não envia dados a um agente.

```bash
lore recall "Qual é o broker atual?" --models "$MODELS" --json
lore recall "Qual é o broker atual?" --models "$MODELS" --shared-only
```

A saída JSON identifica o projeto, os IDs entregues, o contexto e o indicador de truncamento. Cada trecho inclui revisão, seção e fontes. A opção `--shared-only` exclui memórias privadas do retorno. O limite padrão é conservador e conta até 2.000 bytes UTF-8, incluindo delimitadores, para respeitar o teto de 2.000 tokens em BPE por bytes. O contexto pode ficar vazio. Verifique nas fontes se o fato pedido está comprovado.

## Outras referências

- [Guia operacional](docs/guide.md) · [Compatibilidade](docs/guide.md#compatibility) · [Notas da versão](docs/notas-versao.md)
- [Plano de implementação](docs/plano-implementacao.md) · [Checklist](docs/checklist.md) · [Meta de recuperação](docs/retrieval-90.md)
- [Resultados de escala](benchmarks/escala.md) · [Comparativo completo](benchmarks/field-peers.md)
- [Instalação](docs/instalacao.md) · [Consolidação](docs/consolidacao.md) · [Sincronização](docs/sincronizacao.md) · [MCP](docs/mcp.md)
