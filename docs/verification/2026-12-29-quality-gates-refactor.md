# Judgment and source quality-gate refactor — 2026-12-29

Base commit: `11c5ea6a9b52601db897adc432aade32c99b383f`.

## Scope and observed defects

The original provider accepted a resolved conclusion when all assessed evidence had a contradictory or neutral stance, or the sole supporting source was disputed/invalid. The original URL shape check could throw on malformed URL syntax or classify shared/private-looking addresses and malformed authorities as public-looking. The input-character budget omitted serialized evidence metadata; a mutable structured output could also bypass fresh schema validation.

- Centralize no-network URL and evidence consistency checks in `quality_checks.py`; the runtime assembler includes it.
- Require a resolved automatic judgment to have matching stance, positive relevance and reliability, and at least one source not marked INVALID/DISPUTED. Reject mismatched or duplicate evidence IDs. Apply the gate both at the OpenAI boundary and before the API saves an automatic judgment.
- The guard tests consistency, not semantic correctness, source authenticity, or truth. Disputed or invalid source metadata does not establish that the underlying claim is false. Conflicting evidence can still require human review.
- Validate the serialized JSON payload character count before the AI call; this is not a token estimate. Revalidate mutable structured output. Bump default prompt/rule versions and URL method version to v2; historical records are preserved.

## Local verification

Python 3.12.16. Runtime assembly and compileall succeeded. Four standalone unittest methods in test_quality_checks.py passed. Five provider-boundary methods were executed with in-memory model fixtures, the original enum definitions, and an injected fake provider client; the old code reproduced failures/errors and the revised code passed all five methods. No live calls or DNS lookups occurred.

SQLAlchemy, pytest and OpenAI SDK were unavailable in this environment, and package installation could not resolve pytest. The complete DB/API regression suite, Docker build and paid/live provider checks are **not verified**. These methods test structural and logical consistency, not actual model answer accuracy.

To run in an environment with the repository requirements installed:

```sh
python tools/assemble_runtime.py
cd .runtime-build/backend
python -m unittest discover -s tests -p 'test_quality_checks.py' -v
python -m unittest discover -s tests -p 'test_provider_quality.py' -v
python -m pytest -q
```
