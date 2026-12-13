# Respostas com evidência em perguntas naturais

## O que avaliar

A [avaliação anterior](cobertura.md) separava perguntas explícitas antes da busca. Agora usamos [oito pedidos sintéticos](natural.jsonl) em português e inglês, com uma busca densa pelo pedido completo. Seis exigem duas memórias e dois pedem detalhes ausentes. O segundo pedido traz uma premissa falsa sobre Kafka. Os fatos vêm do mesmo projeto de desenvolvimento já explorado. As perguntas não constituem um teste cego de generalização.

O trabalho [ALCE](https://arxiv.org/abs/2305.14627) motiva examinar a correção da resposta e o suporte pelas citações separadamente. [Lost in the Middle](https://arxiv.org/abs/2307.03172) motiva verificar se mais contexto ajuda a usar a informação. Este piloto não varia a posição de forma controlada. As listas de três e dez são prefixos do mesmo ranking.

## Protocolo

1. Selecionar 63 memórias vigentes de loja e acrescentar as mesmas 2.048 notas sintéticas da rodada de cobertura. Usar BGE-M3 FP32 com FAISS exato, sem decompor a pergunta, sem filtragem por escore e sem reordenador.
2. Apresentar cada pedido em uma sessão nova com zero, três ou dez notas numeradas. O texto da instrução é fixo. O agente não recebe rótulos, IDs internos ou notas de outros pedidos. As condições sem notas medem se o agente reconhece a ausência de informação quando instruído a usar apenas as fontes fornecidas. Não equivalem ao uso habitual de um agente autorizado a consultar o código.
3. Conferir os fatos solicitados e as referências contra as notas daquela sessão. Uma positiva completa exige os dois fatos com suporte e sem erro. Para a segunda pergunta, exigir também a correção da premissa. Uma resposta parcial informa apenas parte dos fatos. Uma abstenção indica falta de evidência sem afirmar o dado pedido. Nas negativas, uma resposta que fornece um valor sem base é um erro, mesmo se citar uma nota sobre o assunto.
4. Avaliar separadamente a cobertura do ranking e a resposta. As classificações são anotadas por leitura das respostas. A revisão independente confere a correspondência com as fontes. Não há juiz automático de equivalência semântica.

## Reprodução local

Prepare ort e os artefatos bge-fp32 conforme a [comparação de modelos](comparacao.md#reprodução-em-linux). No Linux, execute a recuperação sem acesso à internet e gere os prompts a partir do ranking versionado.

```bash
systemd-run --user --pipe --wait --quiet --working-directory="$PWD" \
  -p RestrictAddressFamilies=AF_UNIX --setenv=PYTHONPATH="$PWD/src" \
  "$D/ort/bin/python" -m benchmarks.natural "$D" > "$D/natural.json"
diff -u benchmarks/natural-cpu.json "$D/natural.json"
uv run --locked --offline python -m benchmarks.answer_prompts > "$D/prompts.jsonl"
```

O gerador verifica o hash do conjunto de dados, a revisão do modelo, os IDs e a cardinalidade dos resultados. Os comandos acima não chamam serviços de geração. A CI valida os prompts localmente sem usar contas ou baixar modelos.

## Sessões do Codex

A geração utilizou o serviço externo do Codex em sessões efêmeras. Enviamos cada campo `prompt` pelo stdin em um diretório temporário vazio, separado do repositório, uma vez por pergunta e condição. A ferramenta foi codex-cli 0.177.3 com o modelo padrão informado pelo cliente em cada execução. A configuração foi a seguinte, com o texto de uma única pergunta e suas notas já montados em `prompt`. A execução consome a conta configurada. Não faz parte do benchmark offline ou da CI.

```bash
printf '%s' "$prompt" | codex exec --ignore-user-config --ephemeral \
  --skip-git-repo-check -s read-only -c 'web_search="disabled"' \
  -c 'model_reasoning_effort="low"' --disable hooks --disable memories \
  --disable apps --disable plugins --disable shell_tool -
```

As [respostas coletadas](codex-answers.jsonl) identificam o pedido por número de linha de natural.jsonl, começando em 1. O campo k indica a quantidade de notas. Uma citação [n] aponta para a posição n da linha correspondente em [natural-cpu.json](natural-cpu.json), começando em 1. O texto da nota pode ser conferido no prompt gerado. Uma única execução por condição não estima a variação do modelo. Os clientes recebem instruções próprias e os modelos padrão podem mudar.

## Piloto com Codex

O cliente identificou o modelo como `gpt-6.3-astra` nas 24 sessões. A tabela separa as seis perguntas com resposta das duas negativas. As fontes cobertas contam apenas IDs esperados nas positivas.

| Notas por pedido | Fontes cobertas | Completas | Parciais | Abstenções nas positivas | Negativas sem valor inventado |
|---|---:|---:|---:|---:|---:|
| 0 | 0/12 | 0 | 0 | 6 | 2/2 |
| 3 | 7/12 | 2 | 3 | 1 | 2/2 |
| 10 | 11/12 | 5 | 1 | 0 | 2/2 |

| Pedido | Com três notas | Com dez notas |
|---|---|---|
| 1. Catálogo | Abstenção | Parcial, TTL em [7]. A persistência ficou fora do ranking. |
| 2. Fila de pedidos | Parcial, destino em [2] | Completa, corrige a premissa em [5] e informa o destino em [2]. |
| 3. Relatórios | Completa, [1] e [2] | Completa, [1] e [2]. |
| 4. Memória em MB | Reconhece a ausência | Reconhece a ausência. |
| 5. Imagens | Parcial, limite em [1] | Completa, formato em [9] e limite em [1]. |
| 6. Importação | Parcial, CSV em [3] | Completa, CSV em [3] e lote em [4]. |
| 7. Fraude | Completa, [1] e [3] | Completa, [1] e [3]. |
| 8. Webhooks | Distingue tentativas em [1] de intervalo ausente | Mantém a distinção. |

As afirmações que responderam aos fatos pedidos estavam apoiadas nas notas citadas. Citar o conjunto todo ao apontar falta de informação não prova ausência em outras fontes. Neste recorte, as três novas respostas completas usaram notas nas posições 4, 5 e 9. A pergunta sobre o catálogo continuou incompleta porque a14, a fonte sobre PostgreSQL, não foi recuperada. A ausência de erros nas duas negativas é insuficiente para concluir que o agente sempre ignora distrações.

**Decisão provisória** — manter dez resultados como referência ampla e três como controle. O próximo teste deve incluir mais negativas plausíveis, pedidos com histórico contraditório e consultas que recuperem a fonte ausente sem depender da pontuação do usuário. A comparação com Claude permanece pendente por falha de autenticação. Nenhuma resposta dele foi incluída. A CLI do Lore e o teste reservado permanecem inalterados.

## Busca complementar com Codex

A rodada seguinte usa somente Codex. Selecionamos retrospectivamente os seis pedidos que ficaram parciais ou sem resposta com três notas (1, 2, 4, 5, 6 e 8). Os quatro respondíveis dependem de oito fontes. Os pedidos 4 e 8 continuam sem resposta no corpus. A seleção manual não mede se o agente consegue decidir sozinho quando buscar novamente.

O artigo [Query Rewriting for Retrieval-Augmented Large Language Models](https://arxiv.org/abs/2305.14283) e a [expansão de consultas do QMD](https://github.com/tobi/qmd#readme) motivaram testar reformulações. Reutilizamos a implementação local de busca parcial BM25. Para cada pedido preservamos as três primeiras notas vetoriais e completamos até dez referências únicas de três maneiras.

- **Original** usa o pedido inteiro como consulta textual.
- **Reformulada** usa os [termos gerados pelo Codex](rewrites.jsonl) a partir do pedido, das três notas e da resposta anterior. A instrução solicita termos em português, inclusive para perguntas em inglês. Reformulação e tradução variam juntas.
- **Intercalada** alterna as posições das duas listas textuais, começando pela original. Testamos essa hipótese depois de observar erros complementares. Ela precisa de validação em outros pedidos.

Apenas o gerador de termos recebe a resposta anterior. O agente que redige cada resposta final vê o pedido original e as notas numeradas na mesma configuração de sessões efêmeras do piloto. As citações apontam para a lista de IDs de cada linha de [resultados](followup-results.jsonl). As notas vêm exclusivamente das 2.111 memórias ativas da loja sintética. Os registros antigos, contestados e invalidados não entram no índice. A premissa falsa sobre Kafka testa se o agente distingue a proposta da decisão vigente e a fila de pedidos da de webhooks.

### Reprodução da busca

```bash
for mode in rewrite original rewrite_bm25 mixed; do
  uv run --locked --offline python -m benchmarks.followup "$mode"
done
```

O modo `rewrite` imprime as entradas da reformulação. Os demais reconstroem o índice SQLite em diretórios temporários e imprimem as referências e prompts das respostas finais. Esses comandos funcionam localmente com o ambiente já instalado. Não iniciam sessões do Codex. A rodada usou seis gerações de termos e dezoito respostas finais, com reaproveitamento dos termos na intercalada. Em uso real, a estratégia original exige uma consulta textual e outra geração de resposta. A intercalada acrescenta uma geração de termos e uma segunda consulta textual. Não medimos custo financeiro nem latência de ponta a ponta.

### Resultados da busca complementar

A tabela usa somente os seis pedidos selecionados, inclusive nas duas linhas de referência do piloto. As negativas foram avaliadas separadamente.

| Busca | Fontes nas positivas | Completas | Parciais | Abstenções nas positivas | Negativas sem valor inventado |
|---|---:|---:|---:|---:|---:|
| Vetorial, três notas | 3/8 | 0 | 3 | 1 | 2/2 |
| Vetorial, dez notas | 7/8 | 3 | 1 | 0 | 2/2 |
| Original | 6/8 | 2 | 2 | 0 | 2/2 |
| Reformulada | 7/8 | 3 | 1 | 0 | 2/2 |
| Intercalada | 8/8 | 4 | 0 | 0 | 2/2 |

O pedido original encontrou a14 sobre PostgreSQL e a1 sobre RabbitMQ. Não encontrou a25 sobre WebP ou a23 sobre o limite de 250 produtos. A reformulação recuperou essas duas, mas incorporou termos do portal de parceiros no pedido sobre filas e perdeu a1. Intercalar preservou os acertos das duas listas. Nos seis pedidos, o modelo usado para reformular e responder foi `gpt-6.3-astra`.

Manter a intercalada como hipótese experimental. Na próxima rodada, usar perguntas novas com casos de histórico contraditório e mais negativas, além de testar uma regra de acionamento sem selecionar falhas manualmente. O piloto não alterou a CLI nem consultou o conjunto reservado.
