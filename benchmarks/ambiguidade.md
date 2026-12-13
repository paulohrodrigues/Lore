# Intenção em pedidos com códigos

Os [16 pedidos](ambiguous.jsonl) cobrem exclusões, comparações, negação da própria exclusão, códigos sem registro e várias notas para o mesmo código. O desenho dos pares 1–2 e 3–4, que invertem o código solicitado, segue a ideia de contrastar a intenção com palavras semelhantes do [NevIR](https://aclanthology.org/2024.eacl-long.139/). Esta rodada não reproduz o conjunto acadêmico. O ponto de partida é o [índice literal do Lore](codigos.md).

## Hipótese e limites

A busca experimental interpreta alguns comandos imediatamente antes de um código, como “ignore”, “desconsidere”, “skip” e “instead of”. Se a ordem for negada por “não”, “not” ou “never”, mantém o código. Uma menção positiva prevalece se o código também aparecer em uma exclusão. A regra não interpreta toda a gramática nem o alcance de uma negação sobre listas.

O método preserva notas que mencionam um código solicitado mesmo quando também mencionam um excluído. Se houver um código solicitado sem correspondência, informa essa ausência no prompt. Sem nenhuma correspondência solicitada, a variante experimental não entrega notas em pedidos com códigos. Isso pode omitir informações independentes sobre outros assuntos da mesma pergunta. As instruções e os rótulos de avaliação são separados.

Usamos 2.125 notas sintéticas vigentes da loja. Às 2.111 notas originais somamos os dois jobs da rodada anterior e doze exemplos sobre sincronização. A consulta textual é a mesma nas duas variantes, com no máximo sete notas. Os dois grupos usam os mesmos candidatos BM25 e o índice literal em memória. Não há busca vetorial nesta rodada.

## Resultado

| Critério | Referência literal | Regra experimental |
|---|---:|---:|
| Primeiro resultado pertinente | 7/14 | 12/14 |
| Todas as fontes nas duas primeiras posições | 13/14 | 13/14 |
| Todas as fontes nas três primeiras posições | 14/14 | 14/14 |
| Perguntas sem resposta com algum resultado | 2/2 | 0/2 |
| Referências selecionadas no total | 91 | 73 |

O ganho ocorreu na ordem das fontes, sem aumento de cobertura em três posições. A variante identificou as quatro ausências literais (pedidos 7 a 10). Nos pedidos 7 e 8, trouxe a parte disponível da comparação. No pedido 11, a resposta sobre limite do lote e retomada exigiu combinar as posições 1 e 3. A pergunta 13 sobre manutenção recebeu primeiro uma nota sobre o ícone do serviço. No pedido 15, a construção “não quero detalhes de” deixou o código rejeitado em primeiro lugar. O Codex usou a segunda nota.

## Verificação e reprodução

A função `benchmarks.ambiguous.pilot()` reconstrói os nove prompts selecionados para geração. As [respostas](ambiguous-answers.jsonl) usam o número de linha do pedido e citações por posição começando em 1. Enviamos apenas o campo prompt ao Codex em [sessões efêmeras](respostas.md#sessões-do-codex). O agente diferenciou códigos excluídos de pedidos de comparação, sinalizou a ausência de PAY-0042 e ADR-999 e combinou os dados do SYNC-641. A amostra dirigida não estima a taxa geral de acertos nem mede o efeito isolado do aviso de ausência.

Para comparar com os [resultados registrados](ambiguous-results.json), execute `uv run --locked --offline python -m benchmarks.ambiguous`. O comando usa as notas sintéticas, sem chamadas a agentes. Os campos expected, ignored e missing dos pedidos são rótulos de conferência. A seleção usa apenas o texto da pergunta e as notas elegíveis.

**Decisão provisória** — manter as regras no benchmark. Antes de integrar, avaliar pedidos com partes independentes quando um dos códigos não existe e a ordenação de várias evidências sobre o mesmo código. Não houve recuperação no conjunto reservado nem alteração da CLI.
