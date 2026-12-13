# Cobertura de fontes em consultas compostas

## Pergunta experimental

Quando o projeto acumula milhares de memórias com vocabulário parecido, quantas vezes todas as fontes necessárias estão nos primeiros resultados? A [avaliação de fatos de suporte do HotpotQA](https://arxiv.org/abs/1809.09600) inspira a exigência de cobrir todas as evidências. O [trabalho de Trivedi et al.](https://arxiv.org/abs/2212.10509) motiva comparar uma única busca com várias buscas parciais. Aqui as perguntas já estão separadas por interrogações. Não há raciocínio iterativo, geração de consultas nem dependência da resposta anterior.

Usamos [12 perguntas de desenvolvimento](multi.jsonl), seis em cada idioma. Oito exigem duas fontes e quatro exigem três. Cada pergunta contribui igualmente para a cobertura média, calculada como a fração dos IDs esperados que foram encontrados. Cobertura completa exige todos os IDs da pergunta. Também registramos quantos resultados ficaram fora dos rótulos, incluindo fontes que podem ser úteis como contexto secundário.

O ponto de partida é o conjunto de 63 memórias ativas de loja. Acrescentamos 256, 1.024 e 2.048 [notas operacionais sintéticas](distractors.py) em conjuntos aninhados. As notas combinam 16 temas, quatro ambientes de uso, 16 modelos de frase e dois idiomas. A ordenação por SHA-256 permite reproduzir os mesmos subconjuntos. As notas são únicas por texto, mas repetem estruturas e incluem traduções. Isso força competição entre vizinhos semelhantes. Não representa a distribuição de um repositório real. Mais memórias no índice não aumentam o número de perguntas independentes.

## Comparação

Usamos somente a busca densa exata FAISS com vetores normalizados para isolar o efeito da composição da consulta. As três estratégias sempre devolvem a mesma quantidade de IDs distintos.

- **Inteira** usa uma busca por pergunta composta.
- **Separada** executa duas ou três buscas pelas partes explícitas e intercala as listas por posição, preservando a primeira ocorrência de cada ID.
- **Combinada** intercala a lista inteira com a separada e começa pela inteira. São três ou quatro buscas por pergunta.

Cada modelo codifica as consultas uma vez e reaproveita os vetores nos quatro tamanhos. A comparação fixa a quantidade de memórias, sem equalizar tokens ou custo de inferência. São candidatos recuperados antes da montagem do contexto. Não medimos o comportamento de Claude nem a qualidade da resposta final. Os rótulos são provisórios. O teste reservado permanece sem recuperação.

## Reprodução

Siga a [preparação do ambiente ONNX](comparacao.md#reprodução-em-linux) com as variantes mini-uint8 e bge-fp32. Na raiz do repositório, com o mesmo diretório temporário e os artefatos verificados, execute em Linux com systemd de usuário.

```bash
for v in mini-uint8 bge-fp32; do
  systemd-run --user --pipe --wait --quiet --working-directory="$PWD" \
    -p RestrictAddressFamilies=AF_UNIX --setenv=PYTHONPATH="$PWD/src" \
    "$D/ort/bin/python" -m benchmarks.multi "$D" "$v" > "$D/$v-multi.json"
done
```

Os [resultados completos](multi-cpu.jsonl) incluem os dez primeiros IDs por pergunta na ordem de multi.jsonl, métricas, versões e hashes dos dados. O hash das notas é calculado sobre os textos em ordem, separados por quebra de linha.

## Resultados

Cada célula mostra quantas das 12 perguntas tiveram todas as fontes recuperadas nos primeiros **3 / 5 / 10** resultados.

| Modelo | Memórias | Inteira | Separada | Combinada |
|---|---:|---:|---:|---:|
| bge-fp32 | 63 | 12 / 12 / 12 | 11 / 12 / 12 | 12 / 12 / 12 |
| bge-fp32 | 319 | 8 / 9 / 9 | 11 / 11 / 11 | 9 / 10 / 11 |
| bge-fp32 | 1087 | 7 / 8 / 8 | 10 / 10 / 11 | 7 / 8 / 11 |
| bge-fp32 | 2111 | 6 / 7 / 8 | 10 / 10 / 10 | 7 / 8 / 11 |
| mini-uint8 | 63 | 10 / 11 / 11 | 10 / 10 / 11 | 9 / 11 / 11 |
| mini-uint8 | 319 | 3 / 3 / 7 | 7 / 8 / 10 | 4 / 6 / 10 |
| mini-uint8 | 1087 | 1 / 2 / 3 | 4 / 6 / 8 | 3 / 5 / 7 |
| mini-uint8 | 2111 | 1 / 1 / 2 | 2 / 3 / 8 | 1 / 3 / 5 |

Com 2.111 memórias, BGE-M3 FP32 com a estratégia separada encontrou 26 das 28 fontes em 36 posições (três por pergunta). Com a combinada e dez posições por pergunta encontrou 27 de 28, com cobertura média por pergunta de 97,2%. A única fonte ausente foi a1, sobre a fila de pedidos. O custo em contexto cresceu de dez para 93 posições fora dos rótulos. Esse ganho agregado não garante que uma lista contenha a outra.

MiniLM UINT8 com dez posições passou de 2/12 perguntas completas na busca inteira para 8/12 na separada. BGE-M3 como codificador denso merece seguir na avaliação de bases maiores. Esse experimento não usa o modelo de reordenação BGE. Antes de definir uma configuração padrão, medir uma expansão seletiva do orçamento, consultas naturais sem divisão explícita e o efeito do contexto adicional na resposta do agente. Manter também as avaliações de abstenção e de suporte à resposta. Esta amostra só contém perguntas respondíveis.

## Expansão seletiva do contexto

O artigo [Adaptive-k](https://aclanthology.org/2025.emnlp-main.1017/) investiga o corte da lista conforme diferenças nos escores de similaridade. Os dados salvos aqui contêm posições. Testamos uma hipótese própria baseada na concordância de duas listas, sem reproduzir o algoritmo do artigo. A fusão usa a mesma intercalação com deduplicação da rodada anterior e o [BM25 parcial](referencias.md) com OR.

Comparamos os três primeiros IDs da busca inteira com os três primeiros da separada. Se pelo menos dois coincidem, mantemos três memórias. Se apenas um coincide, expandimos para cinco. Sem coincidência, expandimos para dez. Os três primeiros da separada sempre ficam no início. Para completar as vagas, testamos três ordens.

- **Partes** continua percorrendo a busca por partes.
- **Densa** intercala a pergunta inteira e as partes.
- **Híbrida** intercala a lista textual, a inteira e as partes. A lista textual também intercala as buscas FTS5 de cada parte.

Os limites são exploratórios, escolhidos depois de conhecer a rodada anterior. A seleção usa somente IDs e posições. Os rótulos entram na avaliação. As 12 consultas são as mesmas em todas as escalas. Contamos referências e bytes UTF-8 dos textos selecionados sem metadados. Esses números não medem tokens, tempo de inferência, custo de API ou qualidade das respostas.

Para reproduzir, execute `uv run --locked --offline python -m benchmarks.adaptive` em um ambiente já instalado. O comando verifica as versões dos modelos e os hashes dos textos e perguntas, lê as listas densas de multi-cpu.jsonl e reconstrói o índice textual em diretórios temporários. Os [resultados por consulta](adaptive-results.json) incluem a versão SQLite e o hash da entrada vetorial. Não há nova inferência.

### Resultado da expansão

Cada célula indica quantas perguntas tiveram cobertura completa e, entre parênteses, o total de posições selecionadas nas 12 consultas. As três últimas colunas usam o limite variável.

| Memórias | Modelo | Partes 3 | Partes 5 | Partes 10 | Combinada 10 | Densa 10 | Híbrida 10 | Partes variável | Densa variável | Híbrida variável |
|---|---|---|---|---|---|---|---|---|---|---|
| 63 | mini-uint8 | 10 (36) | 10 (60) | 11 (120) | 11 (120) | 11 (120) | 12 (120) | 10 (36) | 10 (36) | 10 (36) |
| 63 | bge-fp32 | 11 (36) | 12 (60) | 12 (120) | 12 (120) | 12 (120) | 12 (120) | 11 (36) | 11 (36) | 11 (36) |
| 319 | mini-uint8 | 7 (36) | 8 (60) | 10 (120) | 10 (120) | 10 (120) | 9 (120) | 7 (60) | 7 (60) | 8 (60) |
| 319 | bge-fp32 | 11 (36) | 11 (60) | 11 (120) | 11 (120) | 11 (120) | 11 (120) | 11 (47) | 11 (47) | 11 (47) |
| 1087 | mini-uint8 | 4 (36) | 6 (60) | 8 (120) | 7 (120) | 7 (120) | 8 (120) | 7 (72) | 6 (72) | 7 (72) |
| 1087 | bge-fp32 | 10 (36) | 10 (60) | 11 (120) | 11 (120) | 11 (120) | 11 (120) | 10 (57) | 10 (57) | 10 (57) |
| 2111 | mini-uint8 | 2 (36) | 3 (60) | 8 (120) | 5 (120) | 5 (120) | 5 (120) | 5 (70) | 3 (70) | 3 (70) |
| 2111 | bge-fp32 | 10 (36) | 10 (60) | 10 (120) | 11 (120) | 11 (120) | 10 (120) | 10 (63) | 10 (63) | 10 (63) |

Na maior base, BGE-M3 com expansão densa selecionou 63 posições (4.180 bytes) para as mesmas dez perguntas completas da busca por partes com três resultados (36 posições, 2.330 bytes). A combinada com dez resultados cobriu 11 perguntas em 120 posições (8.521 bytes). Na consulta sobre cupom e promoção, a expansão parou em cinco e perdeu a7, a memória sobre o cupom. A concordância parcial entre listas não garante cobertura completa.

MiniLM com expansão por partes passou de duas para cinco perguntas completas com 70 posições, abaixo das oito com 120 posições. A inclusão de BM25 no limite variável ficou em três com as mesmas 70 posições. A busca textual ajudou em alguns tamanhos menores, sem ganho consistente. Os modelos consultam a mesma base sintética, com poucos exemplos independentes.

**Decisão** — não ativar expansão por concordância na CLI. Manter BGE-M3 combinado com dez resultados como referência de cobertura na maior base e a busca por partes com três como referência de contexto curto. Antes de ajustar outra regra, comparar essas referências em perguntas naturais sem divisão explícita e medir se o agente usa as evidências adicionais.
