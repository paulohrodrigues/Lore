# MCP local por stdio

O servidor expõe quatro ferramentas pela [biblioteca oficial Python](https://github.com/modelcontextprotocol/python-sdk). A [inicialização](https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle) negocia a versão do protocolo. Os contratos das ferramentas têm versão própria. As respostas são JSON em conteúdo textual e incluem `schema_version` igual a 1.

| Ferramenta | Entrada | Resultado |
|---|---|---|
| lore_search_v1 | query | Mesmo contexto, IDs e indicação de corte de `recall` |
| lore_read_v1 | identifier | Markdown vigente e revisão de um UUID |
| lore_propose_memory_v1 | title, text e source | Proposta privada validada, sem salvar |
| lore_propose_consolidation_v1 | proposal | Objeto de consolidação validado, sem aplicar |

Use um cliente local confiável, um processo por projeto e configure o diretório de trabalho para o projeto inicializado. Instale as dependências do grupo native. Dentro do projeto, use `lore mcp-access shared --models "$MODELS"` para permitir somente memórias compartilhadas ou `lore mcp-access all --models "$MODELS"` para incluir privadas. A permissão é por projeto para os clientes MCP locais. A autorização do hook Codex é independente. Não habilite o servidor se não quiser enviar contexto ao agente conectado.

Exemplo de [configuração no Codex](https://developers.openai.com/codex/mcp/) com caminhos absolutos a substituir.

```toml
[mcp_servers.lore]
command = "/caminho/para/current/lore"
args = ["mcp"]
cwd = "/caminho/para/projeto"
tool_timeout_sec = 60
```

Use `lore mcp-access off` para revogar o acesso. Sem permissão, com fonte indisponível ou parâmetros inválidos, as ferramentas retornam `error: unavailable`. O servidor não oferece comandos para gravar notas, aprovar propostas ou alterar permissões. Revise as sugestões antes de executá-las localmente com `lore remember` ou `lore consolidate`. O acesso de um agente a outras ferramentas, como um shell local, depende da configuração do próprio cliente.

O teste automatizado usa duas associações com o mesmo nome, compara leitura e busca, nega acesso após revogação e verifica o transporte com um cliente que aguarda cada resposta. Execute `uv run --locked --group native pytest -q tests/test_mcp.py`.

No ensaio após a revisão do servidor, o Codex CLI consultou a ferramenta por stdio em um projeto sintético com o hook desligado. Recuperou Veludo-615 com a referência ADR-454 e respondeu SEM DADOS após a revogação. O agente citou a referência documental em vez do UUID interno.
