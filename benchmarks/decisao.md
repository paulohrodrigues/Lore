# Quando buscar mais evidência

O [piloto de busca complementar](respostas.md#busca-complementar-com-codex) escolheu falhas manualmente. Aqui o Codex recebe [dez novos pedidos](decision.jsonl) sem indicação de quais têm resposta. Seis têm resposta em dez fontes ao todo e quatro pedem informação ausente. Há cinco em cada idioma. Os pedidos incluem premissas enganosas sobre uma transportadora, uma fila de pedidos e um código de pagamento.

O [Self-RAG](https://arxiv.org/abs/2310.11511) explora decisões de recuperação e reflexão. Usamos uma instrução explícita sem treinar o modelo. A segunda busca reaproveita o método de consulta reformulada e intercalação da rodada anterior. O objetivo é testar se a decisão do agente preserva os acertos de buscar sempre e reduz chamadas.

## Protocolo

1. Usar BGE-M3 FP32 e FAISS com as 2.111 notas sintéticas vigentes da loja. Os registros expirados, contestados e invalidados não são apresentados. O histórico mencionado em um dos pedidos é uma alegação do usuário.
2. Gerar uma resposta inicial para cada pedido a partir das três primeiras notas. Na mesma chamada, o Codex indica se falta informação em `search` e gera termos de busca em português para todos os casos. A instrução de gerar termos mesmo quando o agente já considera a resposta completa permite comparar as estratégias. Não há rótulos nem dados da segunda busca nessa etapa.
3. Para cada pedido, preservar as três primeiras notas e completar até dez posições distintas por intercalação dos resultados BM25 do pedido original e dos termos gerados. Em uma nova sessão, enviar o pedido original com essas notas, sem a primeira resposta ou a decisão do agente.
4. Comparar nunca buscar de novo (primeira resposta), buscar sempre (segunda resposta) e buscar sob demanda (segunda se `search` for verdadeiro, primeira nos demais casos). Para isolar a decisão, reutilizar as respostas observadas. A avaliação gera vinte respostas. A economia de chamadas da estratégia seletiva é simulada. Cada complemento usa duas consultas textuais e uma geração adicional. A geração inicial inclui termos mesmo na estratégia sem complemento. Não medimos tempo, tokens ou custo financeiro.
5. Conferir as afirmações com as notas citadas. Uma resposta completa precisa cobrir todos os dados pedidos, incluindo a correção de premissas falsas. Ausência de um dos dados é resposta parcial se houver outro dado correto e sustentado. Avaliar separadamente as quatro negativas. Pedir busca em uma negativa pode ser razoável porque o agente desconhece o restante da base. Contabilizar essas buscas como custo, sem classificá-las automaticamente como falhas.

## Reprodução

O [ambiente de recuperação](comparacao.md#reprodução-em-linux) requer a variante bge-fp32. Os comandos seguintes usam a rede IP bloqueada para a inferência e dados locais para reconstruir as entradas. As listas são ordenadas por pergunta e as citações começam em 1.

```bash
systemd-run --user --pipe --wait --quiet --working-directory="$PWD" \
  -p RestrictAddressFamilies=AF_UNIX --setenv=PYTHONPATH="$PWD/src" \
  "$D/ort/bin/python" -m benchmarks.natural "$D" --decision > "$D/decision.json"
diff -u benchmarks/decision-cpu.json "$D/decision.json"
uv run --locked --offline python -m benchmarks.decision first
uv run --locked --offline python -m benchmarks.decision always
uv run --locked --offline python -m benchmarks.decision selective
uv run --locked --offline python -m benchmarks.decision_metrics
```

Apenas o campo `prompt` foi enviado ao Codex externo, usando a [configuração efêmera do piloto](respostas.md#sessões-do-codex) em diretórios vazios. A execução local acima não inicia agentes. O relatório automático calcula cobertura de IDs e chamadas, sem tentar deduzir qualidade semântica. `lost_complete` conta perguntas com cobertura completa se a busca fosse sempre feita e incompleta na estratégia avaliada. `gained_complete` compara a cobertura com a primeira etapa. Os resultados semânticos dependem da leitura das [respostas iniciais](decision-first.jsonl) e das [respostas após o complemento](decision-always.jsonl).

## Resultado

Codex CLI 0.177.3 informou o modelo `gpt-6.3-astra` nas vinte sessões. As colunas de chamadas e complementos representam o que cada estratégia usaria para os dez pedidos. A última coluna conta respostas que reconheceram o detalhe ausente sem inventar seu valor.

| Estratégia | Chamadas ao modelo | Complementos | Fontes recuperadas | Respostas completas | Negativas corretas |
|---|---:|---:|---:|---:|---:|
| Nunca | 10 | 0 | 9/10 | 5/6 | 4/4 |
| Sob demanda | 15 | 5 | 9/10 | 5/6 | 4/4 |
| Sempre | 20 | 10 | 9/10 | 5/6 | 4/4 |

O agente solicitou outra busca nos pedidos 3, 4, 5, 9 e 10. Os quatro últimos não têm resposta no corpus. Nos demais pedidos, as três notas iniciais bastaram, inclusive para corrigir as premissas sobre FRETE-503 e PAY-024. Em relação a buscar sempre, a decisão teria evitado cinco das dez buscas complementares e cinco das vinte chamadas ao modelo. Nenhuma das cinco buscas solicitadas melhorou a resposta.

O pedido 3 permaneceu parcial. A nota a29 sustentou Redis Streams para devoluções. A decisão a1 sobre RabbitMQ para pedidos ficou fora dos dez primeiros resultados vetoriais e dos primeiros 50 retornados por cada consulta textual parcial. As notas 6, 7 e 9 da segunda etapa mencionam o monitoramento da fila de pedidos sem identificar a tecnologia. O agente reconheceu a lacuna nas duas respostas.

**Decisão provisória** — manter o acionamento em avaliação. Nesta amostra não houve caso em que uma segunda busca pudesse completar a resposta com os candidatos recuperados. A próxima rodada deve testar como separar as entidades mencionadas em uma comparação e diversificar os resultados quando há muitas notas quase iguais. Incluir exemplos novos em que uma segunda busca seja útil para medir o custo de deixar de acioná-la. O piloto usa uma execução por condição e dados sintéticos. Não altera a CLI nem usa o teste reservado.
