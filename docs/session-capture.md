# Session capture trial

The previous skill requested one decision. Reproduce the baseline by saving
only the final note in the three-topic fixture in `tests/test_session.py`.
Run that test module to verify batch creation, retries, conflict handling,
project grants and local checkpoints. The fixture measures capture separately
from retrieval.

On Linux, one installed CLI run with a disposable project and GNU time
gave these observations. Disk counts Markdown bytes only.

| Input | Result | Wall time | Peak RSS | Total note bytes |
| --- | --- | ---: | ---: | ---: |
| Single final decision | 1 created | 0.37 s | 41,872 KiB | 397 |
| All three | 2 created, 1 existing | 0.40 s | 42,144 KiB | 1,191 |
| Same batch again | 3 existing | 0.41 s | 42,016 KiB | 1,191 |

A separate Codex trial on the development build used three synthetic commit
titles, explicit confirmation and an open PDF proposal. With checkpoints off,
the agent saved the earlier two decisions, found the third via authorized
recall and skipped the proposal. The commits had no file changes. The user
supplied the merge evidence. One trial cannot estimate general recall or
prove recovery from a lost transcript. Later safeguards also route reused
source locators and competing drafts to review.

Only the agent verifies meaning and provenance. The CLI checks structure and
detects literal overlap. It scans local records under a lock, so larger stores
can increase CPU and memory costs. Each note is published independently.
A failure can leave a prefix written. Exact retries recognize that prefix.
The optional journal keeps only hashed session keys and Git hashes outside
the search index. The first observed commit is a baseline. Review ranges
against the user's scope before attributing changes to a session. Hook errors
are silent and a missing session ID prevents lookup. See the
[C32 plan and sources](plano-implementacao.md#c32--session-decision-capture-260).
