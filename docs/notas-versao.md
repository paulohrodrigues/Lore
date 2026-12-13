# Lore 0.1.0.dev0 — notas de desenvolvimento

Distribuição local experimental a partir do checkout. A versão permanece de desenvolvimento e o comando é `lore`. Não há publicação no PyPI.

## O que pode ser experimentado

- Captura privada explícita, busca textual e histórico em Markdown. A [instalação Linux](instalacao.md) usa Python gerenciado, dependências fixadas e gerações com rollback. Não há migração de esquema nesta versão.
- Busca híbrida com BGE-M3 e FAISS exato. A [avaliação de escala](../benchmarks/escala.md) separa cobertura de candidatos, cobertura no contexto e custo de consulta. O agente ainda precisa conferir o conteúdo das fontes.
- [Integração Codex](decisoes/codex.md) por skill e hook. O agente pode produzir uma proposta para o chamador gravar localmente. [MCP](mcp.md) por stdio com autorização separada e sem aplicação automática das propostas.
- [Consolidação](consolidacao.md) com aprovação humana e auditoria. [Git](sincronizacao.md) com publicação explícita de revisões compartilhadas. A remoção de uma memória não desfaz divulgação anterior.

## Compatibilidade e limites

| Componente | Linux x86-64 | macOS 15 e Windows |
|---|---|---|
| Instalação nativa em CI, FTS5, ONNX e FAISS | Verificada | Verificada nos runners |
| Instalador gerenciado, rollback e remoção | Ensaio local | Sem suporte validado |
| CLI e ensaio offline completo | Verificados | Sem ensaio completo |
| Daemon, hook e Codex | Ensaios sintéticos | IPC ainda específico de Linux |
| Git e MCP | Git com remoto local e MCP por stdio | Sem validação ponta a ponta |

A CLI aceita Markdown v1. O rollback troca o software instalado. Não restaura alterações nas memórias ou na branch compartilhada. A atualização deve ocorrer com os daemons parados. Antes de adotar uma versão estável, concluir a revisão dos rótulos do teste reservado, validar o segundo agente e reavaliar os limites de qualidade e tempo em acervos reais autorizados. Não há evidência de resistência geral a instruções maliciosas nas notas, nem ensaio de publicação por HTTPS.

## Contrato proposto para o segundo agente

Claude Code é o próximo candidato. A validação permanece adiada a pedido do usuário. O desenho segue os [hooks](https://code.claude.com/docs/en/hooks) e as [skills](https://code.claude.com/docs/en/skills) documentados pelo fornecedor.

- Dar ao adaptador uma permissão própria por projeto, inicialmente desligada. Não herdar permissão de Codex ou MCP.
- Instalar `/historiador` e `/consolidar` com `disable-model-invocation: true` e preservar configurações existentes. Reutilizar as propostas JSON e a revisão explícita da CLI.
- Em `UserPromptSubmit`, validar o diretório do evento. Consultar a mesma recuperação autorizada, tratar notas como dados não confiáveis e devolver somente contexto adicional delimitado. Prosseguir em até dois segundos mesmo com erro, atraso ou serviço ausente. Não registrar prompts.
- Em ambiente temporário, repetir as sessões A e B de C2 com o hook desligado, autorizado e revogado. Comparar fonte, validade da decisão e consumo, incluindo instrução indevida e projeto homônimo. Testar reinstalação e remoção seletiva.
