# Avaliação de recuperação do Lore

The synthetic-v2 corpus contains fictional English and Portuguese examples. [Independent AI review and automated validation](portal-v1.md) preceded the frozen v1 reserved run.

| Conjunto | Projeto | Memórias | Ativas | Perguntas com resposta | Sem resposta |
|---|---|---:|---:|---:|---:|
| Ajuste (`dev`) | loja | 66 | 63 | 18 | 6 |
| Teste reservado (`test`) | portal | 66 | 64 | 19 | 5 |

## Como revisar os rótulos

Em [queries.jsonl](queries.jsonl), confira cada consulta contra [memories.jsonl](memories.jsonl) do mesmo projeto. O campo `expected` lista as fontes vigentes que respondem à consulta. Uma lista vazia indica que o agente deveria se abster. Para sugerir uma correção, comente na linha da pergunta com o ID da evidência e a justificativa.

- Na loja, a migração da fila de pedidos para Kafka é uma proposta. Outras filas do mesmo projeto já usam Kafka. No portal, a fila de pedidos já usa Kafka.
- PAY-042 tem causas diferentes nos dois projetos. Os códigos ADR-999 e AUTH-404 só aparecem em registros invalidados.
- Verifique se uma pergunta aceita outras fontes ativas ou depende de contexto ausente. A avaliação não inclui histórico de conversa.

Freeze labels and evaluation parameters before retrieval. Use independent AI review and automated checks on fresh data. The original public test split is consumed.

## Como reproduzir a referência textual

Com o ambiente provisionado, execute na raiz do repositório

```sh
uv run --locked --offline python -m benchmarks.fts5
```

O avaliador usa diretórios temporários, sem acessar o armazenamento de projetos do usuário. Somente a loja é materializada em Markdown v1. Cada registro tem um título neutro e um trecho. Os UUIDs são determinísticos e a data de consulta é fixa. A execução usa as funções de reconstrução e busca do Lore com até 50 resultados. IDs desconhecidos ou inativos interrompem a avaliação.

O JSON mostra o ranking por pergunta e o SHA-256 do texto UTF-8 dos dois arquivos JSONL com quebras de linha LF, separados por um byte nulo. Versão medida nesta rodada

```text
7f8c337860629eeca7d0cc72214b2d0ec88499a706a0cab4a3c2aeff829b6600
```

## Resultado local em dev

A busca retornou a fonte correta em primeiro lugar em 9 das 18 consultas com resposta. Nas outras 9, não retornou resultados. As 6 consultas sem resposta geraram listas vazias.

| Métrica | Valor |
|---|---:|
| Recall@50 | 0,500 |
| MRR@50 | 0,500 |
| nDCG@10 | 0,500 |
| Falsos positivos nas consultas sem resposta | 0/6 |

As três métricas de ranking são médias por consulta com resposta, com relevância binária. Coincidem porque há uma fonte esperada por pergunta e os acertos ocorreram na primeira posição. Este conjunto mede melhor a cobertura do que a ordenação de vários candidatos.

Por exemplo, `fila de pedidos` encontrou a decisão a1. A pergunta `Já migramos a fila de pedidos para Kafka?` ficou sem resposta porque a busca exige todos os termos na mesma seção. A comparação futura deve medir se uma alternativa recupera essa evidência sem tratar a migração planejada como concluída.

Em uma execução em Linux x86_64, Ryzen 5 1600, 31 GiB de RAM, Python 3.12.3 e SQLite 3.45.1, a reconstrução levou 404 ms. Nas 24 consultas seguintes, a mediana foi 13,2 ms e o p95 foi 19,1 ms. O tempo inclui conferência dos arquivos, consulta e validação dos resultados dentro do processo. A criação das fixtures e a inicialização da CLI ficam fora da medição. Essa amostra pequena não verifica a meta de 10 mil trechos, o isolamento entre repositórios ou a qualidade de respostas de um agente.

Veja também a [comparação de modelos e estratégias de busca](comparacao.md) e as [referências técnicas e acadêmicas](referencias.md).

[Veja como o tamanho do índice afeta a cobertura de perguntas com múltiplas fontes.](cobertura.md)

[Respostas a perguntas naturais com zero, três e dez notas](respostas.md).

[Decisão do Codex de buscar mais contexto](decisao.md).

[Diversificação dos candidatos da busca complementar](diversidade.md).

[Teste de robustez com identificadores raros](robustez.md).

[Códigos explícitos e identificadores incidentais](codigos.md).

[Pedidos ambíguos, negações e códigos ausentes](ambiguidade.md).

## Decision lifecycle

Run `python -m benchmarks.lifecycle` from the checkout with native dependencies
on Linux. CI uses a deterministic keyword provider. Run with
`--models ~/.cache/lore/models` in a v2 environment to measure local EmbeddingGemma.
Queries and documents are fixed multilingual development fixtures. Staging
receives structured input. No model interprets the original conversation.
Capture counts distinct saved decisions, recall counts required occurrences
among saved decisions and joint success requires every expected ID per question.
Separate controls measure abstention. Indices in the report start at zero.

| Baseline | Capture | Required evidence | Complete questions | False positive negatives | Seconds | Peak KiB | Project bytes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Synthetic | 6/6 | 8/8 | 7/7 | 0/2 | 0.52 | 67,868 | 61,330 |
| Gemma | 6/6 | 5/8 | 5/7 | 0/2 | 3.19 | 723,332 | 104,171 |

The model missed the duplicate stock question and the combined item and
freight query. One run per provider includes initialization and indexing.
These samples cannot establish field quality or agent compliance.

### C43 corrective experiment

Combine existing exact title matching with local semantic scores. Two distinct,
unique titles in a three-word conjunction require at least 0.40 each. A short
permission question requires one unique topic at 0.46 with a 0.15 lead over
other documents. These exploratory thresholds were selected on development
examples. They can still select a wrong aspect of the right topic.

On the same Gemma fixtures this recovered all 8 required occurrences across
7 questions with both negative controls empty (4.19 s, 1,241,180 KiB peak
RSS and 104,171 project bytes). Before and after, the separate informal
suite found all 255 positives and falsely returned evidence on 6 of 150
negatives. Its median selection time was 88.27 and 56.85 ms respectively,
peak RSS 741,988 and 742,080 KiB and index size 675,885 bytes in both runs.
Concurrent workloads differed. No speedup or held-out quality claim follows.

Independent review found a new false return for a cache security question
against a cache expiry policy. Permission fallback now also requires the
operation family to be present in the title. The updated Gemma run retained
8/8 required occurrences and rejected all three negative probes, including
the new model-only hard case (2.52 s, 723,872 KiB peak, 104,171 bytes).
Operation vocabulary is intentionally limited and does not prove equivalence.
