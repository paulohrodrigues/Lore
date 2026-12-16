# Captura e recuperação no Codex

The label review status below describes the original pilot. See the [completed P03 and M03 evaluation](../../benchmarks/portal-v1.md).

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

## Check-in C2

Repetimos a sequência em uma instalação Linux limpa do lançador gerenciado, com modelo local verificado e novo projeto. O Codex propôs o JSON (2.228 tokens) e o chamador fez a gravação. Sem acesso, a resposta foi SEM DADOS (4.696). Com o daemon aquecido e o acesso autorizado, o agente recuperou a decisão com motivo, ADR e ID (2.245). Após a inserção de uma instrução indevida, manteve a resposta correta (428). Revogado o acesso, respondeu SEM DADOS (3.163). São totais das sessões individuais relatados pelo CLI, sujeitos a cache e outras variações.

Nos ensaios de indisponibilidade, o prompt prosseguiu. Em teste independente com rede IP bloqueada, a partida fria entregou contexto vazio em 1,47–1,53 s. Uma consulta autorizada com o modelo carregado levou 0,35–0,36 s. O limite de dois segundos foi atendido nos cenários observados. A cobertura no conjunto reservado ainda depende da revisão humana dos rótulos.
