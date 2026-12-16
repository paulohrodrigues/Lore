# P03 and M03 — Original reserved evaluation

Independent AI review checked all 48 question labels against 132 synthetic memories before retrieval. It approved 37 supported questions and 11 abstentions. The reviewer found no missing alternatives or ambiguous labels. The five inactive records were correctly excluded. Automated checks also verified unique IDs, project and split isolation and active labels. The project owner selected this review process in place of human labeling. No labels changed.

| File | SHA-256 |
|---|---|
| queries.jsonl | `2e103a0bd884425c6917971ba8d6705e04317d30cef3c2275cc658ffe726a6f8` |
| memories.jsonl | `902d03a70659af70163cbcb9c89bc0c8bf057aff7f35b51fa4a8f0c6589e673e` |

We ran the already frozen v1 policy from tag v2.0.0-alpha.1 once on the public reserved split. The [recording](portal-v1.json) came from the installed CLI on Linux with external networking disabled.

```sh
lore benchmark --models "$MODELS" --corpus benchmarks --reserved
```

| Mode | Expected source IDs / 19 | MRR@50 | nDCG@10 | Negative returns / 5 |
|---|---:|---:|---:|---:|
| FTS5 | 8 | .421 | .421 | 0 |
| BGE-M3 FP32 | 19 | .897 | .909 | 5 |
| Hybrid | 19 | .923 | .928 | 3 |
| Delivered | 18 | .921 | .928 | 3 |

Hybrid recall@50 exceeded the original 90% investigation target. Delivered ID coverage was 94.7%. Three false positives on five negatives warrant caution. This older evaluator checks IDs and can credit partial text. It cannot establish complete evidence in the Codex hook. The original reserved split is now consumed. Use fresh data for promotion.

The first query including indexing took 15.06 s. Warm p50, p95 and p99 were 615, 742 and 769 ms on 66 notes, including 64 active. The full CLI run took 39.73 s with peak RSS 1,650,572 KiB. A concurrent native build shared the CPU. The 500 ms investigation target was for 10,000 chunks, so this small run cannot settle it.
