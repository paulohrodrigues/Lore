# Diversidade na busca complementar

## Diagnóstico

O [pedido 3](decision.jsonl) compara as filas de pedidos e de devoluções. A primeira busca vetorial encontrou a29, sobre devoluções. A fonte a1, sobre pedidos, ficou na posição 141 na busca textual original e 67 na reformulada. Com limite de 50 candidatos por lista, nenhum reordenador posterior poderia selecioná-la. Há 64 notas sintéticas em português que repetem o tópico "fila de pedidos" em diferentes contextos operacionais. O tamanho da lista e a repetição dos temas são problemas distintos.

A avaliação reutiliza os dez pedidos de [decisão](decisao.md) e os seis de [busca complementar](respostas.md#busca-complementar-com-codex). São dez perguntas respondíveis e seis negativas, com 18 pares esperados de pergunta e fonte. As rodadas são conhecidas e algumas memórias aparecem em mais de um pedido. Usamos as três notas vetoriais iniciais e os termos gerados anteriormente pelo Codex. Completamos até dez referências distintas em todas as estratégias.

## Métodos

O [OpenSearch](https://docs.opensearch.org/3.10/search-plugins/search-pipelines/system-generated-search-processors/) amplia o conjunto de candidatos antes de aplicar MMR. A proposta de [Carbonell e Goldstein](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf) equilibra relevância e redundância. A [diversificação por aspectos de Santos](https://theses.gla.ac.uk/4106/) motivou testar a representação de assuntos distintos na lista. As variantes locais são aproximações para o corpus do Lore.

- **Referência** intercala as duas buscas parciais BM25 com 50 candidatos por lista.
- **Ampla** aumenta o teto para 250 por lista. Todas as variantes seguintes usam esse mesmo teto.
- **MMR** seleciona sucessivamente a maior diferença entre relevância e similaridade máxima com as notas já escolhidas. A relevância é o maior escore BM25 normalizado pelo pico de cada lista. A similaridade é Jaccard entre conjuntos de palavras. Empates preservam a ordem da intercalação.
- **Pares** agrupa candidatos por pares consecutivos de palavras das consultas após remover palavras frequentes, acentos e pontuação. Alterna entre esses grupos e intercala o resultado com a lista ampla. Os pares são aproximações de assuntos e podem atravessar limites de frase.
- **Pares com raridade** aplica uma heurística exploratória do Lore. Dentro de cada grupo, prioriza a maior média dos valores de IDF das palavras distintas da nota inteira. Cada valor é o logaritmo natural de (1 + número de notas) dividido por (1 + número de notas com a palavra), com a divisão dentro do logaritmo. O cálculo considera as 2.111 notas ativas. Isso favorece textos que acrescentam vocabulário diferente dos modelos repetidos.

## Resultado

| Estratégia | Fontes recuperadas | Perguntas com todas as fontes |
|---|---:|---:|
| Referência | 17/18 | 9/10 |
| Ampla | 17/18 | 9/10 |
| MMR | 16/18 | 8/10 |
| Pares | 17/18 | 9/10 |
| Pares com raridade | 18/18 | 10/10 |

Cada estratégia selecionou 155 referências no total, incluindo as negativas. O número de candidatos por lista cresceu até cinco vezes. A implementação recalcula estatísticas locais e examina os pares de consulta nos candidatos. Não medimos tempo nem consumo de tokens. MMR também perdeu a1 no pedido 2 da rodada de busca complementar. Na variante com raridade, a1 entrou em quarto lugar na pergunta sobre as duas filas.

Para limitar chamadas externas, repetimos a geração apenas na pergunta que motivou o diagnóstico e nas seis negativas. O [Codex](diversity-answers.jsonl) respondeu corretamente sobre as tecnologias atuais com as fontes [4] e [1] e não confirmou o histórico expirado. Indicou os detalhes ausentes nas seis negativas. As outras nove positivas foram avaliadas somente por cobertura. O resultado 10/10 mede recuperação das fontes, sem garantir respostas completas.

**Decisão provisória** — manter a heurística no benchmark. O vocabulário raro pode favorecer identificadores acidentais ou erros de digitação. O ganho de uma fonte em casos conhecidos e com 2.048 distratores gerados por modelos repetitivos precisa ser validado em perguntas inéditas, textos variados e notas com termos raros irrelevantes. A CLI e o teste reservado continuam inalterados.

## Reprodução

Com o ambiente instalado, execute `uv run --locked --offline python -m benchmarks.diversity`. O comando reconstrói o índice em diretório temporário. Os [rankings registrados](diversity-results.json) incluem os IDs por estratégia e as posições das fontes esperadas nas duas listas, original e reformulada. Um valor nulo indica ausência nos 250 candidatos. A chave question dos rankings refere-se à linha da rodada de origem. Nos arquivos de respostas desta rodada, question é a posição em rows, começando em 1. A função `benchmarks.diversity.pilot()` reconstrói as sete entradas. Somente o campo prompt foi enviado ao Codex, com a [configuração efêmera do piloto](respostas.md#sessões-do-codex). A CI não realiza chamadas externas aos modelos.
