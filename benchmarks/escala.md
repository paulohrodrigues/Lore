# Escala da recuperação exata

Com mil notas, a mediana quente caiu de 5,55 s para 461 ms. A cobertura de candidatos ficou em 17/18 e a do contexto entregue em 14/18. Com dez mil notas, **a meta de p95 quente de 500 ms continua em aberto**. A cobertura caiu para 13/18 nas duas etapas. Nos dois tamanhos houve contexto indevido em 3 das 6 perguntas sem resposta. Estes números medem recuperação em desenvolvimento, sem geração pelo agente.

## Medições em Linux

| Variante | Índice (s) | Reparo (s) | RSS pico (MiB) | Disco (MiB) | Primeira (ms) | Quentes p50 / p95 / p99 (ms) | FAISS p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| [scale1000](scale-results/scale1000.json) | 135.5 | 6.9 | 1637 | 9.6 | 5910 | 5550 / 5998 / 6577 | 0.50 |
| [opt1000](scale-results/opt1000.json) | 130.9 | 7.0 | 1638 | 9.6 | 6040 | 1000 / 1068 / 1113 | 0.58 |
| [fast1000](scale-results/fast1000.json) | 211.7 | 6.7 | 1638 | 9.6 | 5669 | 461 / 537 / 566 | 0.49 |
| [scale10000](scale-results/scale10000.json) | 422.1 | 70.7 | 1834 | 59.3 | 57741 | 6179 / 6918 / 7176 | 5.20 |
| [fast10000](scale-results/fast10000.json) | 64.2 | 62.5 | 1761 | 59.3 | 49250 | 1258 / 1507 / 1511 | 5.46 |

O número no nome é a quantidade de notas. A referência de mil usa o código de 5bb8e90. As variantes opt1000 e scale10000 reutilizam metadados com a leitura portátil. As variantes fast incluem também a leitura Linux por descritor de diretório. Não houve execução de dez mil com a referência original. Dentro de cada tamanho, os hashes do corpus e todas as métricas de qualidade coincidiram entre variantes. Isso não garante rankings idênticos.

A primeira chamada após reconstrução tem o modelo carregado e metadados frios. Uma única amostra fria por execução é insuficiente para estimar percentis frios. As 23 seguintes usam o mesmo provedor. Os [tempos individuais](scale-results/) estão nos arquivos com sufixo `-ms.json`. A tabela usa o posto arredondado para cima nas 23 quentes. Os JSON principais incluem a primeira nas 24 e informam separadamente a carga do modelo. O p99 é o máximo observado. Ensaios e testes locais se sobrepuseram, portanto os tempos têm ruído.

O índice inclui a geração de vetores ausentes. O campo `unique` conta textos enviados ao codificador na construção. Em fast10000 reutilizamos uma cópia do cache SQLite de vetores sintéticos de scale10000, por isso o contador é zero. **Os tempos de construção dessas duas linhas não são comparáveis.** O reparo corrompe deliberadamente vectors.f32 no projeto temporário e verifica reconstrução com a mesma quantidade de vetores sem nova codificação. Disco soma os arquivos do projeto temporário antes da corrupção, sem modelo ou ambiente. RSS é o máximo do processo.

## Decisão de arquitetura

Critério retrospectivo para manter a otimização local de mil notas — reduzir ao menos pela metade a mediana quente sem perda observada de cobertura ou aumento de falsos positivos. O ganho veio de evitar a interpretação repetida do Markdown e a travessia repetida de diretórios. O cache mantém metadados de uma única origem por provedor. A consulta confere hashes dos arquivos, validade e visibilidade e relê cada nota selecionada para conferir sua revisão. Reiniciar o provedor descarta o cache. O índice continua exato em ambos os caminhos.

Com dez mil notas, a pesquisa vetorial exata isolada consome poucos milissegundos. ANN ou particionamento não justificam o risco de perder fontes. Ver também o [comparativo anterior](comparacao.md). Antes de alterar a política, investigar os distratores repetidos e medir separadamente o custo da leitura integral, da validação e da ordenação. A consulta fria de quase 50 s inviabiliza depender de um processo novo a cada prompt nesse volume.

## Limite do ensaio vetorial

Em [100 mil](scale-results/scale100000.json) e [um milhão](scale-results/scale1000000.json) executamos apenas FAISS IndexFlatIP com vetores aleatórios normalizados de 1.024 dimensões e semente 42. A geração com inserção levou 2,13 e 24,93 s. Os vetores brutos ocupam 409,6 MB e 4,096 GB. O pico de RSS foi 578 e 4.138 MiB. A busca de todos os vizinhos teve p95 de 82,5 e 1.108,3 ms. As 24 autoconsultas em cada volume recuperaram o próprio vetor em primeiro lugar. Isso só verifica o índice. O custo de codificação e de manter cópias em disco limitou o teste completo a dez mil. Faltam qualidade semântica, reparo e custo do Markdown nesses volumes.

## Reprodução

Ryzen 5 1600, 31 GiB de RAM disponíveis ao sistema, Linux 7.0.0-38-generic, Python 3.12.3, FAISS CPU 1.16.1, ONNX Runtime 1.32.0, NumPy 2.5.5. Preparar o diretório de modelos da [política v1](politica.md) com BGE-M3 FP32 e definir MODELS para esse caminho.

```sh
uv sync --locked --group native
for size in 1000 10000 100000 1000000
do
  .venv/bin/python -m benchmarks.scale "$MODELS" "$size" "/tmp/lore-$size.json"
done
```

Cada execução começa com cache vazio. Para comparar, copiar o mesmo scale.py para um checkout isolado da referência e, na variante intermediária, usar o snapshot.py da referência com o restante da versão final. O gerador usa as 24 consultas dev da loja. As primeiras mil notas têm textos distintos. A partir de 2.111 textos o gerador repete distratores com IDs diferentes para pressionar o ranking. O conjunto reservado permanece fechado.
