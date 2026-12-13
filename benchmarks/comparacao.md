# Recuperação local no conjunto de ajuste

## Decisão provisória

Levar MiniLM FP32 com FTS5 estrito e RRF para a próxima rodada. Acertou 16/18, com MRR@50 de 0,920 e nDCG@10 de 0,924. UINT8 igualou essas três medidas e economizou memória, mas a separação das negativas caiu ligeiramente. Manter ambos e BGE FP32 como referência de separação. As seis negativas são insuficientes para afirmar superioridade. Nenhuma mudança na CLI.

MiniLM FP32 errou a pergunta em inglês sobre o broker atual (a24 em vez de a1) e a do desconto na primeira compra (a45 em vez de a7). A variante seletiva evitou esses dois erros, porém deixou de recuperar também três acertos. Antes do teste reservado, revisar os rótulos, ampliar as negativas de desenvolvimento, testar reordenação dos candidatos e congelar o critério de abstenção.

## Resultados

As cinco primeiras colunas numéricas contam acertos na primeira posição entre 18 perguntas respondíveis. RRF usa a busca estrita e OR+RRF usa a parcial. Todas as combinações sem abstenção com vetor sugeriram fontes em 6/6 negativas. Consulte as [medições por variante e consulta](dev-cpu.jsonl) para métricas de ranking, versões, carga e indexação.

| Variante | Densa | RRF | OR+RRF | Blend | Seletiva | AUC | p50 ms | p95 ms | RSS MiB | Arquivos MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bge-fp32 | 14 | 15 | 12 | 13 | 13 | 0.87 | 63.0 | 78.3 | 1582 | 2179 |
| bge-int8 | 13 | 15 | 12 | 12 | 13 | 0.852 | 35.2 | 54.2 | 955 | 558 |
| e5-fp32 | 14 | 15 | 12 | 13 | 10 | 0.63 | 7.1 | 9.5 | 916 | 465 |
| e5-int8 | 13 | 14 | 12 | 13 | 9 | 0.583 | 6.5 | 8.3 | 512 | 129 |
| e5-st | 14 | 15 | 12 | 13 | 10 | 0.63 | 22.8 | 59.9 | 870 | 465 |
| mini-fp32 | 13 | 16 | 13 | 13 | 13 | 0.824 | 6.2 | 8.1 | 911 | 457 |
| mini-st | 13 | 16 | 13 | 13 | 13 | 0.824 | 21.2 | 27.5 | 826 | 458 |
| mini-uint8 | 13 | 16 | 12 | 13 | 13 | 0.806 | 5.6 | 7.8 | 508 | 122 |

## Método

O [levantamento de projetos e artigos](referencias.md) orientou as hipóteses. Usamos 63 memórias ativas de loja e 24 consultas de desenvolvimento do synthetic-v2. Os rótulos ainda aguardam revisão humana. O projeto portal ficou reservado. As medidas avaliam recuperação de fontes, sem geração de respostas.

A referência FTS5 do Lore acertou 9/18 em primeiro lugar e não sugeriu nada nas seis negativas. A união de termos com filtragem de palavras frequentes acertou 12/18, mas sugeriu fontes em 3/6 negativas. Por exemplo, ADR-999 compartilha um prefixo com decisões existentes.

Cada vetor é normalizado e a busca exata usa FAISS IndexFlatIP. E5 recebe os prefixos query e passage. ONNX usa a média com máscara para E5 e MiniLM e o vetor da sentença ou CLS para BGE. RRF soma 1/(60 + posição) para até 50 candidatos de cada lista. Blend combina em partes iguais o escore lexical parcial dividido pelo máximo e o cosseno reescalado entre mínimo e máximo do projeto inteiro. Essa normalização pode ficar cara em bases maiores.

A variante seletiva só usa RRF com FTS5 estrito quando o maior cosseno supera o máximo das negativas restantes, excluída a própria consulta. Caso contrário, usa FTS5 estrito. Com máximos distintos e FTS5 sem falsos positivos, exatamente uma negativa passa por construção. Esse 1/6 não serve para desempatar modelos ou prever erros futuros. A AUC compara os maiores cossenos nos 108 pares de perguntas com e sem resposta, com meio ponto no empate. Mede separação, sem garantir que a fonte esteja correta.

## Reprodução em Linux

Os [identificadores, revisões e hashes](models.json) fixam os artefatos. Licenças declaradas nos cartões de [E5](https://huggingface.co/intfloat/multilingual-e5-small), [BGE original](https://huggingface.co/BAAI/bge-m3) e [conversão Xenova](https://huggingface.co/Xenova/bge-m3) são MIT. [MiniLM](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) declara Apache-2.0. BGE INT8 e FP32 têm exportadores diferentes, o que impede atribuir toda diferença à quantização. Para Sentence Transformers (ST), restringimos os pesos a safetensors. O snapshot BAAI só oferecia pesos PyTorch em bin para essa rota. E5 INT8 usa o arquivo nomeado AVX512 VNNI em máquina AVX2.

O provisionamento requer rede e vários GB. Use uma pasta dedicada. Os ambientes são temporários e separados da CLI.

```bash
set -e
D=$(mktemp -d)
variants="e5-fp32 e5-int8 mini-fp32 mini-uint8 bge-int8 bge-fp32 e5-st mini-st"
uv run --locked python -m benchmarks.artifacts "$D" $variants
uv export --locked --no-dev --group native --no-emit-project --no-hashes -o "$D/base.txt"
for env in ort env; do
  uv venv --python 3.12 "$D/$env"
  uv pip install --python "$D/$env/bin/python" -r "$D/base.txt" tokenizers==0.22.2
done
uv pip install --python "$D/env/bin/python" torch==2.8.0+cpu --index https://download.pytorch.org/whl/cpu
uv pip install --python "$D/env/bin/python" sentence-transformers==5.1.2 transformers==4.57.3 sentencepiece==0.2.1 tokenizers==0.22.2 huggingface-hub==0.36.2
for v in $variants; do
  py=ort
  if [[ "$v" == *-st ]]; then py=env; fi
  systemd-run --user --pipe --wait --quiet --working-directory="$PWD" \
    -p RestrictAddressFamilies=AF_UNIX --setenv=PYTHONPATH="$PWD/src" \
    "$D/$py/bin/python" -m benchmarks.compare "$D" "$v" > "$D/$v.json"
done
```

Cada processo verifica os hashes antes da carga. A restrição de sockets permite apenas AF_UNIX. Em Ryzen 5 1600, Linux, quatro threads e lotes de oito documentos, medimos o pico RSS até o fim da busca vetorial e 72 buscas individuais após indexação e aquecimento (três passagens). A latência inclui codificação e FAISS. Exclui carga, FTS5, fusão e geração. Uma execução por variante, com cache do sistema e carga variáveis. Os testes da CI cobrem a lógica sem baixar modelos.

## Abstenção em perguntas pareadas

A [pesquisa sobre resposta seletiva sob mudança de domínio](https://aclanthology.org/2020.acl-main.503/) motiva medir o que se perde ao recusar respostas. Aqui avaliamos apenas recuperação no mesmo projeto, sem treinar um calibrador. A [estratégia de fusão inspirada no QMD](referencias.md) permanece fixa.

Criamos [12 pares de desenvolvimento](pairs.jsonl) sobre assuntos próximos, seis em cada idioma. Cada par tem uma pergunta respondível e outra sobre um detalhe ausente. A calibração usa exclusivamente as seis negativas originais. Por modelo, calculamos dois limites independentes, o maior cosseno observado e a maior diferença entre os dois primeiros cossenos. Cada regra usa RRF quando seu sinal supera estritamente o limite correspondente e recorre ao FTS5 estrito nos demais casos. Nenhuma das 24 novas perguntas teve retorno do FTS5 estrito. Assim, neste recorte, RRF equivale ao ranking denso e o retorno ao FTS5 significa abstenção.

Cada célula mostra **fontes corretas em primeiro lugar entre 12 positivas / sugestões indevidas entre 12 negativas**.

| Modelo | RRF | Cosseno | Diferença |
|---|---:|---:|---:|
| MiniLM FP32 | 10 / 12 | 9 / 2 | 8 / 4 |
| MiniLM UINT8 | 10 / 12 | 10 / 2 | 7 / 4 |
| BGE-M3 FP32 | 12 / 12 | 11 / 6 | 7 / 4 |

Sem filtro, MiniLM errou a fonte de duas positivas em ambas as versões. Com qualquer filtro, todos os acertos perdidos nas positivas correspondem a abstenções. MiniLM UINT8 com limite de cosseno preservou dez acertos e rejeitou dez negativas. BGE com o mesmo método ganhou um acerto e sugeriu quatro fontes indevidas adicionais. A amostra é pequena, sintética e tem pares correlacionados. A diferença de um acerto não estabelece superioridade da quantização.

Ambos os MiniLM com limite de cosseno sugeriram evidência para as colunas obrigatórias do CSV e para o responsável pela análise de fraude. As fontes informam o formato do arquivo e o critério para análise. O próximo experimento deve medir se um verificador de suporte rejeita essas associações sem perder as respostas corretas. Não adotar um limiar na CLI antes de validar em outros casos.

Para reproduzir, use o comando acima com as variantes mini-fp32, mini-uint8 e bge-fp32 e acrescente `--pairs` após `"$v"` na chamada de benchmarks.compare. Grave em arquivos separados. As [medições](pairs-cpu.jsonl) incluem em results, na ordem de pairs.jsonl, rótulos, previsões e sinais. Os tempos abrangem as 48 perguntas de desenvolvimento em três passagens. O teste reservado segue sem execução.
