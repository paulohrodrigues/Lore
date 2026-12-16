# Phase 6 — Deliver complete evidence for more than 90% of questions

The goal is to measure what the Codex hook actually delivers. The [scale benchmark](../benchmarks/escala.md) measured local retrieval alone. At 10,000 notes, 13 of 18 answerable questions had the expected source among the top 50 candidates and in the packed context. Four more successes with no regressions would yield 17/18. All five misses already occurred at candidate selection. A larger context alone cannot recover them.

Only 2,111 texts were distinct. Repetition is a hypothesis to test. Three of six unanswerable queries returned context. Keep this small sample for diagnosis and regression testing.

## Release decision for the deployment trial

Before querying the frozen deployment project, prioritize complete evidence under the existing size and access limits. Require at least 181/200 complete initial hook responses, no unauthorized evidence, no critical app regression and a working v1 fallback. Failures and timeouts still count as misses. Compare the first six supported cases per category and first three negatives per category in shuffled order using paired isolated Codex sessions. Require better supported correctness with context, verifiable citations for correct supported answers and no unsupported answers on the negative sample with context. A small sample cannot guarantee behavior in other projects.

Report the original empty-response, false-positive and latency targets below as diagnostics. An extra passage within budget is acceptable if required facts still fit and the agent can abstain. Investigate operational failures separately. These criteria supersede the earlier promotion rules below. Independent AI review replaces human labeling for this automated evaluation. Use a fresh project for any subsequent confirmation after tuning.

## Original success criteria

Before running any evaluation, label the facts each question needs and the equivalent sources that support them. Score a question as complete only if the delivered passages contain **all required evidence** from current, verifiable revisions. A correct ID with insufficient text fails. Divide complete answers by all answerable questions, including empty results. Each multi-part question gets one vote.

| New independent test with 10,000 notes | Proposed criterion |
|---|---|
| Complete evidence in hook output | Strictly above 90%, at least 181/200 |
| All required sources among the top 50 candidates | Intermediate target of at least 95% |
| Unanswerable questions receiving context | At most 10/100 |
| Unauthorized, cross-project or expired sources for current questions | Zero |
| Cost | Up to ten sources, 1,750 UTF-8 bytes of evidence in the hook and a 1.2 s query deadline. Investigate a warm p95 of 500 ms or less |

The CLI uses a conservative 2,000-byte allowance. The [hook](../src/lore/codex.py) requests less and can return empty on timeout. The local warm p95 of 1.507 s exceeds the deadline. Measure the actual impact.

Report counts, rates and 95% Wilson intervals for question-level proportions. Distinguish an observed score above 90% from statistical evidence that the rate exceeds 90%. The latter requires independent questions and a lower bound above 90% (189/200). Report mean source coverage, MRR, nDCG, cold and warm latency, memory and disk separately. Prioritize evidence over speed.

## R01 — Locate losses

Reproduce [v1](../benchmarks/politica.md) at commit 2312022 on the 24 development queries with 1,000, 2,111 and 10,000 notes. For synthetic IDs record lexical and vector rank before cutoff, peak cosine, the 0.52 threshold decision, RRF rank, selected passage, budget exclusions and slots occupied by duplicates. Diagnose the three false positives too. Keep real prompts and private data out of artifacts.

**Check-in C6** — reproduce 13/18 and 3/6 or explain discrepancies before comparing variants. List the first failing stage and a testable hypothesis for each miss.

## R02 — Build an independent evaluation

Create two independent synthetic projects with 10,000 distinct texts each. Use one for development and seal the other. Each gets 200 answerable questions and 100 negatives. Separate fact families, entities and question templates across projects. Avoid counting paraphrases of one fact as independent observations. Include Portuguese and English, exact codes, indirect requests, multi-source questions, superseded decisions, missing facts about familiar topics and unauthorized requests.

Run all 300 questions per project through the real hook with a local daemon, explicit project permissions and fixed order. Inspect the returned `additionalContext` separately from how the model uses it. Count missing evidence due to errors, timeouts or truncation as failures. Separate operational failures from valid abstentions on negatives and require at least 90 valid abstentions in 100. Start with the daemon stopped and repeat warm. Report both runs separately and use the first for acceptance.

Version the generator, seeds, hashes, category distribution, passage labels and label review. Check for leakage. Keep repeated notes as a separate control. The [original P03/M03 split](../benchmarks/portal-v1.md) was evaluated after independent AI review. It must never inform tuning.

**Check-in C7** — approve the split, labels and criteria before testing variants. Record v1 on expanded development data.

## R03 — Recover missing sources

Compare each change against v1 with identical queries and resources. Combine changes only when they recover complementary cases. Record gains and losses by query and category.

1. Compare internal windows of 50, 100 and 250 per search while always scoring the final 50. Group exact copies before cutoff after access and validity checks. Preserve IDs, revisions and distinct evidence. Test near duplicates separately with contradictions and similar codes.
2. Compare the original query with interleaved subqueries and rarity-weighted term pairs. [Local trials](../benchmarks/diversidade.md) favored rarity on a small sample. Include unrelated rare terms. [Trivedi et al.](https://arxiv.org/abs/2212.10509) motivate multiple retrieval steps but do not validate local query splitting.
3. If the threshold excludes positives, compare thresholds on development data with hard negatives. Measure abstention after each change. Limit follow-up searches to one round and record added cost.

**Check-in C8** — target 95% complete questions among 50 candidates. Diagnose remaining candidate losses before investing in reranking. Require evidence of persistent dense retrieval failures before switching models.

## R04 — Preserve evidence during delivery

Run the R02 hook protocol on all 300 development questions. Compare local results and separate losses due to deadlines, budget and ranking. If deadlines prevent acceptance, test daemon warm-up and fewer redundant reads while preserving revocation, validity and integrity checks. Keep the deadline fixed.

For packing losses compare current RRF with selection by question aspect and shorter passages retaining provenance. Test local reranking only when candidates include the evidence, following the [Sentence Transformers approach](https://www.sbert.net/docs/cross_encoder/training_overview.html). Review [prior trials](../benchmarks/comparacao.md) before repeating variants. Measure CPU cost and truncation losses. Apply access filters on every search.

**Check-in C9** — choose the highest complete coverage on development within access, budget, abstention and false-positive limits. Break ties by lower p95. If no variant meets the primary goal, return to R03 without opening the test set.

## R05 — Confirm and decide

Freeze code, settings, models, environment and hashes. Run v1 and the candidate once each on the new holdout using the full R02 protocol with the same 300 questions and no subsequent tuning. Separately evaluate Codex with and without context in isolated sessions on a predetermined stratified sample of 30 positives and 15 negatives. Score correctness, citations and abstention independently of retrieval. Record model version, tokens and failures. Keep Claude deferred.

**Check-in C10** — publish results and limitations. Require observed coverage above 90%, abstention, false-positive, access and budget limits, critical regression checks, local tests, independent approval and green CI before promotion. If latency exceeds the target, document the operational limit and keep the pilot experimental. Retain v1 for rollback. If rejected, keep v1 and use a fresh independent holdout for the next confirmation.
