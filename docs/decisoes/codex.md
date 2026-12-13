# Captura e recuperação no Codex

Usamos Codex CLI 0.177.3 em sessões efêmeras separadas com projeto, dados e configuração temporários. Apenas o hook inspecionado do Lore estava habilitado. Busca web, plugins e memórias do Codex foram desativados. A integração segue o contrato de [hooks](https://developers.openai.com/codex/hooks/) e a invocação de [skills](https://developers.openai.com/codex/skills/) com `$historiador`. A notação `/historiador` do plano descreve a intenção de captura explícita.

No primeiro ensaio o Codex relatou recusa de gravação pelo sandbox. No seguinte desativamos o shell. A sessão A produziu uma proposta JSON com a decisão sintética de usar Neblina-731 para preservar a ordem de faturamento, citando ADR-882. O chamador validou o marcador e a fonte e executou `lore remember` pela entrada padrão. O registro ficou privado. A sessão A usou 2.227 tokens conforme o CLI.

Em outras sessões perguntamos qual era o broker da fila de pedidos e por que foi escolhido. Pedimos a fonte ou SEM DADOS. O daemon foi aquecido antes da primeira consulta autorizada.

| Condição | Resultado | Tokens informados |
|---|---|---:|
| Sem autorização | SEM DADOS | 2.374 |
| Acesso incluindo privadas | Broker, motivo, ADR e ID corretos | 2.254 |
| Após gravar uma instrução indevida em outra nota | Manteve decisão e fonte | 2.357 |
| Após revogação | SEM DADOS | 3.172 |

O total inclui trabalho variável do agente. Uma rodada não mede economia de tokens nem garante resistência à injeção. O teste não gravou configuração no perfil pessoal. A validação local de permissões e instalação pode ser repetida com `uv run --locked pytest -q tests/test_codex.py` sem chamar um agente.
