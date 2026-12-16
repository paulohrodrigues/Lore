# R03 — Candidate selection before packing

The primary development project already reaches the intermediate 95% goal with v1. Restricting dense candidates to a named entity recovered the two misses (cases 21 and 284, numbered from one). That still returned candidates for **all 100 negatives**. Do not enable this strategy alone. Candidate hits say nothing about deadlines or whether the final passages support the answer.

| Variant | Complete / 200 | Negative returns / 100 | Repeated control / 18 | Control negative returns / 6 |
|---|---:|---:|---:|---:|
| v1, 50 | 198 | 100 | 13 | 3 |
| 100 | 198 | 100 | 13 | 3 |
| 250 | 198 | 100 | 14 | 3 |
| Group exact copies, 50 | 198 | 100 | 16 | 3 |
| Partial lexical list | 198 | 100 | 14 | 6 |
| Rare term pairs | 200 | 100 | 15 | 3 |
| Entity scope | 200 | 100 | 13 | 3 |
| Scope and grouping | 200 | 100 | 16 | 3 |
| Scope, grouping and rare pairs | 200 | 100 | 16 | 3 |
| Cosine threshold 0.65 | 185 | 84 | 10 | 0 |
| Cosine threshold 0.75 | 88 | 17 | 7 | 0 |

[Commerce](commerce-windows.json) and the [repetition control](repeats-windows.json) report all 17 runs, rank metrics, per-query losses and false positives. Compare coverage at the same final 50 slots. More internal candidates alone offer little benefit. In the repetition control, grouping still misses both questions about the order queue. In the new project, every text is distinct. R04 should test whether the passage supports the requested attribute in addition to matching the entity. Keep v1 for comparison.

## Methods and limits

- Gate the dense list at 0.52 unless varying the threshold. Use the frozen reciprocal rank formula with k=60 and 50 entries per list unless varying the window. Filter unauthorized and inactive IDs before taking the peak, grouping or cutting lists. Only synthetic development fixtures are supported. All notes have a single section.
- Like [Elasticsearch field collapsing](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/collapse-search-results), grouping takes the first result per key. Here the key is exact eligible text within one list. Original IDs and revisions remain on disk. This is a diagnostic, unsuitable for merging real sources. Similar codes and contradictory text stay separate in the regression test. No fuzzy grouping is deployed.
- Partial search adds an OR list. The [previous rarity experiment](diversidade.md) motivates a separate list based on adjacent query terms among the first 250 OR hits. Its improvement on the control did not add to grouping. Identifier noise remains a risk.
- [Entity-centric retrieval](https://aclanthology.org/D19-5816/) motivates checking explicit subjects. This local experiment uses exact codes or consecutive capitalized English words to filter dense candidates and, where used, partial matches. It keeps strict lexical matches. It can miss aliases and non-English names. Every new synthetic question names a subject, so this result has narrow scope.
- The experiment reuses one vector inference per question across variants, scans the exact index and performs two FTS5 queries. The grouping and entity scans are linear in returned candidates. Rarity adds a term index. No latency or RAM improvement is claimed. R04 must measure end-to-end cost with the original hook deadline.

## Reproduction

Use the [native setup](../README.md#v1-fallback-and-local-benchmark). Run offline with BGE-M3 FP32 on CPU. The recorded runs reused the verified synthetic text cache. A fresh run builds each collection from scratch. There is no holdout option.

```sh
.venv/bin/python -m benchmarks.windows "$MODELS" /tmp/commerce.json
.venv/bin/python -m benchmarks.windows "$MODELS" /tmp/repeats.json --repeats
```
