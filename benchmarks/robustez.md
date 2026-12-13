# Robustez da busca complementar a identificadores raros

## Hipótese

Na [rodada de diversificação](diversidade.md), ordenar notas por raridade dentro de cada assunto recuperou uma fonte perdida. A IDF mede a frequência de documentos que contêm um termo, como explica [Robertson](https://dmice.ohsu.edu/bedricks/courses/cs606-ir/papers/robertson_2004.pdf). Um identificador de execução pode ser exclusivo sem dizer nada sobre a pergunta. A hipótese a testar é que esses identificadores deslocam fontes úteis quando a nota inteira ganha pontos por raridade.

## Controle experimental

- Criamos [12 pedidos e 24 fatos](stress.jsonl) inéditos para esta rodada. Cada pedido exige duas fontes. Seis pedidos estão em português e seis em inglês. Todos são sintéticos e respondíveis.
- Partimos das 2.111 memórias ativas do ambiente de desenvolvimento da loja. Com os novos fatos, o controle tem 2.135 documentos. Adicionamos duas ou oito notas operacionais por assunto, totalizando 2.183 ou 2.327 documentos.
- Em cada nível, comparamos duas versões das mesmas notas operacionais. A primeira repete três identificadores em todas as notas extras. A segunda usa três identificadores exclusivos por nota. Mantemos os IDs dos documentos, as demais palavras, o tamanho em bytes e a ordem. Os identificadores não fazem parte dos pedidos. Após observar os resultados iniciais, repetimos o cenário de oito notas por assunto com doze identificadores em vez de três. Dentro de cada par mantivemos o comprimento fixo. Entre três e doze campos, o comprimento varia e também pode afetar o BM25.
- O Codex recebeu apenas o texto de cada pedido, sem fatos nem notas, para gerar [termos no idioma original](stress-terms.jsonl). Foram doze sessões de `gpt-6.3-astra` na [configuração efêmera](respostas.md#sessões-do-codex). A função `rewrite` em [stress.py](stress.py) reconstrói a instrução. Reaproveitamos as mesmas consultas em todos os cenários.
- Isolamos as sete vagas da etapa complementar. Não executamos a etapa vetorial nem reservamos candidatos iniciais específicos. O MMR começa pelo maior escore de relevância e aplica a penalidade de redundância a partir do segundo resultado. Por isso os números não são diretamente comparáveis ao piloto com três notas vetoriais iniciais. A métrica de cobertura completa exige as duas fontes entre os sete primeiros IDs distintos ou entre todos os encontrados quando há menos de sete.

Para reproduzir com as dependências já instaladas, execute `uv run --locked --offline python -m benchmarks.stress`. O script reconstrói sete índices em diretórios temporários e usa os termos salvos, sem chamar serviços externos. Os [resultados](stress-results.json) contêm o hash de cada base, a versão SQLite e os rankings por pedido. O conjunto reservado permanece sem execução.

## Resultados

Cada valor indica quantos dos 12 pedidos receberam ambas as fontes dentro de sete vagas. A coluna de referência usa BM25 intercalado com até 50 candidatos por consulta. A ampla e as demais usam até 250.

| Notas extras por assunto | Identificadores por nota | Referência | Ampla | MMR | Pares | Pares com raridade |
|---|---|---:|---:|---:|---:|---:|
| 0 | Nenhum | 12 | 12 | 12 | 12 | 12 |
| 2 | 3 compartilhados | 12 | 12 | 12 | 12 | 12 |
| 2 | 3 exclusivos | 12 | 12 | 12 | 12 | 12 |
| 8 | 3 compartilhados | 8 | 8 | 12 | 7 | 12 |
| 8 | 3 exclusivos | 8 | 8 | 8 | 7 | 12 |
| 8 | 12 compartilhados | 12 | 12 | 12 | 12 | 12 |
| 8 | 12 exclusivos | 12 | 12 | 12 | 12 | 12 |

Mesmo com cobertura completa em sete vagas, a posição de uma fonte piorou. Como verificação exploratória, contamos as perguntas completas nas três primeiras vagas com oito notas extras e doze identificadores. A variante com raridade passou de 12 para 11 quando trocamos identificadores compartilhados por exclusivos. No quarto pedido, a memória sobre exportação contábil caiu para a quarta posição. A referência manteve 12 nos dois casos. Com três identificadores e oito notas extras, o MMR caiu de 24 para 20 fontes em sete posições. Identificadores diferentes também reduzem a semelhança lexical entre distratores usada pelo MMR.

**Decisão provisória** — manter a variante com raridade como candidata para sete vagas complementares. Antes de ativá-la, testar se ignorar identificadores não solicitados no cálculo de raridade protege a ordem sem prejudicar buscas por códigos explícitos. Os sete cenários reutilizam os mesmos doze pedidos. Os tópicos aparecem literalmente nas notas e o ruído segue padrões sintéticos. A rodada não mede respostas finais, abstenção nem latência do agente.
