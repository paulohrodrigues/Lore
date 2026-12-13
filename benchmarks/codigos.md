# Códigos explícitos e identificadores incidentais

No [teste de robustez](robustez.md), uma nota irrelevante com doze identificadores exclusivos deslocou uma evidência para a quarta posição. Aqui separamos a frequência das palavras da identidade dos códigos. O [capítulo sobre tokenização de Manning, Raghavan e Schütze](https://nlp.stanford.edu/IR-book/html/htmledition/tokenization-1.html) discute os dilemas de segmentar números e identificadores. O [tipo keyword do Elasticsearch](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword) inspira a comparação literal em paralelo à busca textual.

## Regra experimental

A busca usa apenas memórias ativas da loja. Cada comparação mantém o limite de sete referências da etapa complementar. As variantes reutilizam as mesmas listas BM25 com até 250 candidatos por consulta.

- **specific** é a referência anterior de pares de palavras com raridade.
- **masked** remove identificadores antes de calcular a raridade média das palavras distintas. Os textos originais continuam no BM25 e na extração dos pares. Os códigos são removidos da estatística mesmo quando aparecem na pergunta.
- **exact** acrescenta um índice em memória sobre o texto original das notas elegíveis. Um código precisa conter pelo menos uma letra e um dígito ASCII. Preservamos hífen, sublinhado e zeros à esquerda e ignoramos caixa. Apenas o pedido original ativa essa preferência. Intercalamos as listas de correspondências exatas na ordem dos códigos pedidos. Dentro de cada lista, seguimos a posição na variante masked e depois a ordem de entrada. Uma consulta só de códigos e pontuação retorna apenas correspondências exatas. Quando há palavras adicionais, completamos as vagas com a busca textual.

O índice exato pode incluir fontes fora das 250 candidatas. Ele também pode priorizar uma menção incidental ao código. A regra é lexical, sem reconhecimento de domínio. Pode confundir termos como 2FA ou versões com identificadores e não cobre todas as grafias Unicode.

## Resultados

Repetimos os quatro cenários com oito notas extras por assunto da [rodada anterior](robustez.md). Com doze identificadores exclusivos em cada nota extra, remover os códigos da raridade elevou a cobertura completa de 9 para 12 pedidos nos dois primeiros resultados e de 11 para 12 nos três primeiros. Os demais cenários mantiveram a cobertura em ambos os cortes. Em sete vagas, as três variantes cobriram os 12 pedidos nos quatro cenários.

Adicionamos duas notas com códigos distintos por um separador ao cenário de doze identificadores exclusivos. Usamos os [16 pedidos sobre códigos](codes.jsonl) sem reformulação na base de 2.329 notas. Dez têm evidência, dos quais três dependem de duas fontes. Quatro negativas contêm apenas um código e duas contêm também texto. As duas negativas em linguagem natural foram acrescentadas após a inspeção inicial.

| Variante | Top 1 (7 pedidos de fonte única) | Top 2 (10 pedidos) | Top 7 (10 pedidos) | Negativas com algum resultado |
|---|---:|---:|---:|---:|
| specific | 6 | 9 | 10 | 4/6 |
| masked | 6 | 9 | 10 | 4/6 |
| exact | 7 | 10 | 10 | 2/6 |

Com a busca exata, JOB_042 passou à frente de JOB-042 no pedido 9 e as duas notas sobre run0413 e run0423 ocuparam as duas primeiras posições no pedido 8. Nenhum código isolado sem fonte retornou notas. Os pedidos 15 e 16 ainda receberam notas sobre outros códigos devido ao texto adicional. A métrica conta retorno de qualquer nota, sem presumir que o agente aceitou a sugestão.

## Reprodução

Execute `uv run --locked --offline python -m benchmarks.codes` com o ambiente instalado. O programa cria cinco índices em diretórios temporários. Os [resultados registrados](code-results.json) incluem a versão SQLite, os IDs por consulta e as contagens de cobertura. Em cada cenário, a ordem dos resultados segue o arquivo de perguntas correspondente. A função `benchmarks.codes.pilot()` prepara os prompts locais para quatro sessões. O comando de reprodução não chama o agente.

## Verificação com Codex

Escolhemos os pedidos 8, 9, 15 e 16 depois de examinar os rankings. Nas [quatro respostas](code-answers.jsonl), o Codex diferenciou os dois identificadores de execução e os separadores dos jobs. Informou que não podia confirmar ADR-999 e PAY-0042. Também trouxe códigos alternativos, deixando claro que eram diferentes do pedido. As referências são posições na lista de IDs, a partir de 1. Apenas os prompts sintéticos foram enviados ao serviço externo na [configuração efêmera do piloto](respostas.md#sessões-do-codex).

**Decisão provisória** — manter a separação entre raridade e correspondência exata no benchmark. O teste reutiliza distratores artificiais e avalia somente quatro respostas, sem medir custo do índice ou latência. Antes de aplicar à CLI, testar códigos presentes em várias memórias, consultas com negação e códigos parcialmente ausentes. O conjunto reservado segue sem recuperação.
