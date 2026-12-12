# Lore

[Plano de implementação do Lore](docs/plano-implementacao.md)

[Checklist de execução e check-ins](docs/checklist.md)

## Desenvolvimento

Com uv instalado, execute na raiz do projeto.

```sh
uv sync --locked
uv run lore --help
uv run lore --version
```

## Inicializar um projeto

Execute na pasta do projeto que receberá as memórias, apontando para a instalação de desenvolvimento do Lore. No Linux, por exemplo

```sh
~/ia-projects/Lore/.venv/bin/lore init --json
```

| Opção na primeira execução | Comportamento |
|---|---|
| `--storage git-orphan` (padrão) | Cria a branch local `lore/memory` com um commit raiz contendo apenas `.lore-memory` e abre um worktree externo |
| `--storage git-external` | Cria um repositório Git local independente, sem remoto configurado |
| `--storage local` | Usa um diretório sem versionamento, inclusive fora de projetos Git |

O nome opcional `--project` é um rótulo. Worktrees do mesmo repositório compartilham a associação. O comando exibe o caminho de `memories`. Com `--json` também mostra as pastas privadas e de índices, ambas fora do worktree. O diretório padrão no Linux é `~/.local/share/lore/projects/<id>/`.

Repetir o comando preserva a escolha. Trocas de estratégia e colisões de branch são recusadas. O Lore não faz fetch, push nem merge. Se uma referência remota de memória já for conhecida e faltar a branch local, a inicialização para antes de criar histórico divergente. A branch órfã compartilha as permissões do repositório. Um push manual de todas as branches também pode publicá-la.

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

A busca, a indexação e a sincronização ainda estão no plano.

Para validar uma instalação não editável como na CI, execute os passos de [ci.yml](.github/workflows/ci.yml).
