# Colaboração com Git

A sincronização opera sobre o acervo compartilhado de um projeto inicializado com `git-orphan` ou `git-external`. Cada colaborador deve ter o mesmo identificador lógico de projeto. A referência remota é `refs/heads/lore/memory`. No armazenamento separado a branch local é main do repositório de memórias. No modo órfão a branch local é lore/memory e a aplicação conserva a própria árvore e índice.

## Fluxo de revisão

1. Escolha um repositório Git confiável. Os ensaios usaram remotos bare locais sem dados reais. Confira que o endereço e o projeto estão corretos. Vincule uma vez com `lore sync --remote "$DESTINO"`. Informe caminho absoluto ou HTTPS sem credenciais na URL.
2. Use `lore sync --pull` para receber o histórico. Depois de editar as memórias compartilhadas, `lore sync` mostra a prévia local sem acessar a rede. Confira o destino, todos os diffs e as fontes. Remova conteúdo sensível inclusive de comentários. A detecção automática de segredos e referências privadas é parcial.
3. Execute `lore sync --approve "$REVIEW"` para enviar o conjunto revisado. A aprovação depende do destino, das referências e dos conteúdos locais. Para retomar o envio aprovado após perda de conexão, use `lore sync --resume`. Se o conteúdo mudar, gere outra prévia.

A sincronização combina alterações em arquivos distintos e recusa edições divergentes no mesmo arquivo. Preserve uma cópia de trabalho e compare com a versão remota. Para resolver, adote o texto remoto após revisão, receba o estado comum e reaplique a mudança local desejada. Não há envio forçado. Invalide com `forget` em vez de excluir arquivos.

O Lore compara notas vigentes pelas tags `subject:` e só usa o título de uma nota quando ela não tem essas tags. Textos diferentes sob um assunto comum exigem reconciliação. Assuntos distintos podem ocultar contradições. Para criar decisões independentes, use assuntos específicos. Para corrigir uma decisão, invalide a antiga com justificativa e revise o resultado.

O envio constrói a árvore a partir de Markdown revisado. Aprovar compartilhamento torna o conteúdo acessível a quem tem acesso ao remoto. Invalidar ou substituir uma nota não remove o conteúdo dos commits anteriores, dos clones nem dos backups.
