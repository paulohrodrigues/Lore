# Instalação local em Linux

O PyPI já possui um [pacote lore](https://pypi.org/project/lore/) de outro projeto. Não use `pip install lore`. A consulta de 13/12/2026 ao endpoint JSON de `lore-project-memory` retornou HTTP 404, sem garantia de disponibilidade futura. Mantivemos o nome da ferramenta e instalamos exclusivamente a partir deste checkout revisado. Nenhum pacote foi publicado.

## Instalar

Use Python 3.12 e uv 0.10.9 no Linux. Inspecione [o instalador](../scripts/manage.py) e o lockfile antes da execução. Não é necessário sudo. A opção `--models` inclui o download explícito de BGE-M3 com hashes verificados. Omita a opção para preparar apenas o ambiente.

```bash
PREFIX="$HOME/.local/opt/lore"
MODELS="$HOME/.cache/lore/models"
python3 scripts/manage.py install --prefix "$PREFIX" --models "$MODELS"
export PATH="$PREFIX/current:$PATH"
lore --version
```

O prefixo deve ser exclusivo, privado e separado dos modelos e memórias. Use o lançador `current/lore` para que o hook mantenha um caminho estável entre versões. [Autorize o Codex](../README.md#codex-em-linux) separadamente por projeto. A instalação repetida verifica a versão ativa. Uma alteração no checkout exige atualização.

## Atualizar e restaurar

Pare o daemon de cada projeto com `lore stop`. A partir da nova revisão inspecionada, execute o primeiro comando. Use o segundo para restaurar a instalação anterior se necessário.

```bash
python3 scripts/manage.py update --prefix "$PREFIX" --models "$MODELS" --offline
python3 scripts/manage.py rollback --prefix "$PREFIX"
```

A atualização monta uma geração nova e valida os arquivos do pacote contra o checkout antes da troca. A opção offline exige o Python gerenciado, as dependências no cache do uv e os modelos já baixados. Em caso de falha de preparação, a geração ativa continua disponível. O backup contém a instalação anterior. Esta versão mantém o esquema Markdown v1 e não migra memórias. Não houve ensaio de migração entre esquemas reais. O rollback não reverte alterações de dados.

## Remover

Em cada projeto que teve autorização, use `lore agent-access codex off` e `lore stop`. Se instalou a integração, execute o primeiro comando abaixo no mesmo perfil do Codex. O segundo comando remove as gerações gerenciadas ativa e anterior. Os modelos, caches do uv, configurações de projeto e memórias ficam fora delas.

```bash
lore uninstall codex
python3 scripts/manage.py uninstall --prefix "$PREFIX"
```

## Proveniência

O arquivo `current/release.json` registra o SHA-256 de uv.lock, do lançador e dos arquivos do pacote, mais as versões e declarações de licença instaladas. Os hashes locais ajudam a identificar corrupção e dependem de um checkout confiável. Em uma instalação limpa havia 36 distribuições incluindo Lore. As três sem licença no campo principal declararam nos classificadores Apache Software License para tokenizers e MIT para mdurl e markdown-it-py. Os [artefatos do modelo](../src/lore/models.json) têm outra cadeia de hashes. A instalação Linux local não valida redistribuição de binários nem suporte completo a Windows e macOS.
