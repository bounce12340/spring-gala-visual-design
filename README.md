# Spring Gala Visual Design System

**v3.0.1 — one executable workflow, explicit evidence.**

A portable design skill and optional local Python toolkit for corporate gala
graphics: event covers, game rules, video placeholders, event flows, prize
announcements, rankings, queue signs and notices. Visible content defaults to
Traditional Chinese for Taiwan. Public examples contain fictional data.

## What changed

v2 supplied separate validation and rendering scripts. v3 connects them through
one `Pipeline` that owns immutable task/reference snapshots, candidate generation,
machine checks, recorded review and export. The same API powers the CLI.

- SQLite records task state, revision and events. IDs are unique within a workspace.
- Content-addressed image snapshots ensure checked, reviewed and exported bytes match.
- Decoded-pixel hashes detect duplicate images despite changed PNG metadata.
- Source-to-target edit contracts resolve real fields and lock all other fields.
- Exports require complete checks and a review bound to the exact candidate.
- Reviews are honestly labelled operator-recorded observations. Supplying a hash
  does not authenticate a reviewer or establish user approval.
- Wire `schema_version: 1` is separate from engine release provenance.

The existing measured renderers and eight template types remain available. A
native image service is **not bundled**; hosts can integrate an explicitly
authorized provider. The toolkit does not certify visual quality automatically.

## Quick start

Python 3.10+ is required for the optional executable workflow. The Markdown skill
can be used without Python. Install dependencies in your own environment:

```sh
python -m pip install -r requirements-dev.txt -r requirements-layered.txt
```

Provide a real licensed font path and its TTC index. On Linux with Noto CJK,
obtain them using `fc-match -f '%{file}\n%{index}\n' 'Noto Serif CJK TC:style=Bold'`.

```sh
python scripts/gala.py --workspace gala-workspace run examples/v3-game.json \
  --font /path/to/NotoSerifCJK-Bold.ttc --font-index 3 --task-id example-game
python scripts/gala.py --workspace gala-workspace preview example-game candidate.png
python scripts/gala.py --workspace gala-workspace review-template example-game review.json
```

The run stops at `checked`. **Open the candidate image**, inspect its exact copy
and design, then complete the observed fields and checks in `review.json`.
The generated review template contains no prefilled acceptance or observations.

```sh
python scripts/gala.py --workspace gala-workspace review example-game review.json
python scripts/gala.py --workspace gala-workspace export example-game reviewed-delivery
```

The new delivery directory contains the image, `task.json`, `checks.json`,
`review.json` and `manifest.json`. Existing destinations are never overwritten.
The manifest reports `exported_with_recorded_review`, the review kind, and
unverified identity/independence; it never claims user approval.

For edits, host providers, batches, failures and recovery, read
[Workflow v3](references/workflow-v3.md). For v2 callers, read
[Migration to v3](references/migration-v3.md).

## Architecture

| Component | Responsibility |
| --- | --- |
| `model.py` | Canonical task, field registry, defaults and source-to-target edit contract |
| `artifacts.py` | Byte decoding, format/geometry, pixel identity and bounded edit regression |
| `backends.py` | Measured renderer, imported candidate and explicit host callable |
| `reviews.py` | Required observations, task/artifact binding and honest provenance |
| `workflow.py` | Lifecycle, batch order, inspection, review, export and recovery |
| `store.py` | Transactional state, immutable snapshots and optimistic concurrency |
| `cli.py` | Thin command-line adapter to the same workflow |

`legacy.py` is the compatibility boundary around existing validators and
renderers; their logic is reused. A wrong-topic image can pass geometry checks,
but remains unreviewed and cannot export on that basis.

## Validation and packaging

```sh
python scripts/validate-skill.py
python -m unittest discover -s tests -p 'test_*.py' -v
python scripts/build-package.py
```

The deterministic ZIP uses an explicit allowlist and excludes private data,
local run databases, generated artwork and fonts. The standalone skill includes
current operational references rather than concatenating historical workflows.
CI runs tests on Python 3.10 and 3.12 and smoke-tests the extracted package.
See [v3.0.1 skill revalidation](tests/verification-v3.0.1.md), the
[v3.0.0 baseline](tests/verification-v3.0.0.md), and
[defect disposition](tests/defect-disposition-v3.md) for measured results and scope.

## Practical boundaries

This is a local operator-owned workspace. Hashes detect changed data; they do not
protect against an administrator rewriting the workspace and its checksums.
Recorded human/agent reviews are not cryptographically authenticated. Pixel
checks do not perform OCR, infer food shapes or certify approved style. Native
provider quality and actual user acceptance require real observations.

Failed/rejected runs are terminal. Create a new run to retry, preserving the old
record. An interrupted worker is never silently retried. Export uses a final
manifest completion marker; filesystem publication and the SQLite transaction
are not one atomic operation. Recovery is explicit after the worker has stopped.

The [design skill](SKILL.md) remains the entry point for creative guidance.
Historical verification reports remain in `tests/` as historical evidence, not
as proof that the current system or a new image has passed review.
