# Developing Lore

Use English for code comments, documentation, commit messages, PR titles and descriptions, and review comments. Keep README.md in English and update README.pt-BR.md alongside it. Preserve multilingual fixtures, quotes, user content and benchmark evidence in their original languages.

Work incrementally following docs/plano-implementacao.md and docs/checklist.md.

For every feature and fix, follow the user's review workflow.

1. Check scope and acceptance criteria. Implement and test relevant cases. Run the checks in .github/workflows/ci.yml.
2. Request an independent review from another agent specializing in AI and advanced architecture. Require read-only inspection, independent validation, evidence and an explicit verdict. Include scope, criteria, files and test limitations. Where applicable review retrieval quality, privacy, isolation, provenance and cost.
3. If rejected, fix the issues, rerun tests and request review again until approved. If validation or review is unavailable, keep the change pending and record the blocker.
4. Mark work complete only after the delivered version passes validation and review. Record results, limitations and next steps in the checklist. Distinguish local checks from remote CI.

For AI and retrieval decisions, consult reference implementations and relevant research. Record the hypothesis, sources and limitations for Lore. Prioritize evidence quality and recognizing unanswerable questions. Compare latency, memory and disk usage as well.

Before inventing a technique, evaluate existing solutions and combinations of known methods. If a concrete gap remains, propose and test original hypotheses against a reproducible baseline. Distinguish exploratory ideas from validated results.
