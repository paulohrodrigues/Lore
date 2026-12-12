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

A inicialização prepara diretórios. Captura, indexação e sincronização ainda estão no plano.

Para validar uma instalação não editável como na CI, execute os passos de [ci.yml](.github/workflows/ci.yml).
