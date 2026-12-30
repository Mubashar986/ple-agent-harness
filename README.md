# PLE Agent Harness — local research prototype

An early experimental, evidence-first controller for validating benign structured tasks before declaring completion. This project is independent of Google and is **not an official PLE submission**.

## Current implementation (v0.1)
- Resolve conflicting fictional order records using explicit authority and revision.
- Normalize units and calculate known outcomes; abstain on ambiguous evidence.
- Write staged report and bind its bytes and input version to a manifest.
- Verify the actual staged file and independent recomputation before setting a local final pointer.
- Preserve SQLite stage records and distinguish cancellation, rejection and interrupted execution.

## Quick start

Python 3.10+; standard library only. From the repository root:

```sh
python run_checks.py
# Optional: save actual generated artifacts in a fresh directory.
python run_checks.py --out local-results
```

The runner uses fresh output directories; it does not overwrite existing test runs. It invokes both controller policies on twelve original fictional cases in separate local subprocesses. The fixture oracle is not passed to the candidate CLI; this is not an adversarial sandbox.

## Measured initial result

| Policy | Exact original fixture outcomes | Wrong known confirmations |
| --- | ---: | ---: |
| Deliberately weak latest-row baseline | 3/12 | 9/12 |
| Authority + artifact verification | 12/12 | 0/12 |

These are actual deterministic diagnostic tests with same-author fixtures, not AI model inference, generalization evidence, or official PLE scores. Four strict cases correctly abstain, four provide known results, and four stop/reject/interruption without a final pointer. An actual child process exits after staging; injected corruption and updated source are simulated fixture events. No model training, API calls, gated benchmark data or safety-critical task execution has occurred.

## Repository map

- `controller.py` — candidate and baseline policies, staged output and journal.
- `verifier.py` — separate source and content checks, authored by the same researcher.
- `run_checks.py` — reproducible CLI regression runner and exact output evaluation.
- `tests/fixtures/` — original fictional cases and expected results.

## Next
Typed model gateway, bounded execution and wider original tests; actual matched model inference only with eligible authorized free access. Official PLE protocol compatibility, model performance and benchmark readiness are unverified. No private research documents, learning notes, credentials or gated data are included.
