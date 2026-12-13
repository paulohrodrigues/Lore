# Política de recuperação v1

Fixamos a referência para M03 antes de executar o teste reservado. Os hashes de synthetic-v2 e de sua extensão com pares estão em [freeze.py](freeze.py). Alterá-los exige nova versão e registro da decisão. A reprodução com `uv run --locked python -m benchmarks.freeze` usa as primeiras posições já calculadas em CPU, sem nova inferência.

A prioridade é preservar evidências. Escolhemos BGE-M3 FP32 em ONNX CPU pela [cobertura com distratores](cobertura.md), aceitando os 2.179 MiB de arquivos e 1.582 MiB de pico no ensaio original. MiniLM UINT8 continua candidato para máquinas menores. Superou BGE por um acerto na primeira posição no ajuste pequeno. O corte de BGE não se aplica a MiniLM.

- Usar vetores normalizados e produto interno exato. Restringir ambas as listas ao projeto e às fontes autorizadas vigentes antes de calcular o maior cosseno.
- Manter FTS5 estrito. Incluir a lista densa se o maior cosseno for pelo menos 0,52. Esse valor ficou entre a quarta negativa (0,5169) e a menor positiva (0,5275) das 24 consultas originais.
- Aplicar RRF com k igual a 60 e até 50 IDs distintos por lista. Desempatar por ID crescente. Medir até 50 candidatos e entregar até dez fontes dentro de 2.000 tokens. Avaliar separadamente a perda por orçamento em M03.
- Deixar reformulação por agente e regras de negação de códigos fora do caminho automático. [Pedidos mistos](ambiguidade.md) e várias fontes por código continuam casos de regressão para estudos posteriores.

| Ajuste | Primeiro correto | Respondíveis sem retorno | Sem resposta com retorno |
|---|---:|---:|---:|
| Original | 15/18 | 0/18 | 2/6 |
| Pares contrastivos | 12/12 | 0/12 | 11/12 |

O corte falha em distinguir fatos ausentes sobre assuntos conhecidos. É uma política de seleção de candidatos, sem garantia de que eles respondam ao pedido. O agente precisa conferir cada afirmação nas fontes e indicar lacunas. As duas amostras já foram exploradas e não estimam desempenho em produção.
