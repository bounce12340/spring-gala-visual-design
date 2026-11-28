# Workflow v3

## The executable boundary

Use `python scripts/gala.py --workspace PATH COMMAND` or import
`gala.workflow.Pipeline` with `scripts` on `PYTHONPATH`. No network service starts.
The workspace is private; keep it outside public source data. The lifecycle is:

`compiled → generating → candidate → checked → reviewed → exporting → exported`

Generation/inspection/export failures are terminal `failed`; a rejected review
or explicit rejection becomes terminal `rejected`. `checked` means technical
inspection completed, not approval. Retries create a new run and new review.

## Commands

| Command | Effect |
| --- | --- |
| `create REQUEST` | Validate and snapshot a one-image request |
| `run REQUEST --font FONT [--font-index N]` | Create, measured-render and inspect; stop before review |
| `generate TASK --font FONT [--font-index N]` | Generate an existing compiled task's candidate |
| `prepare TASK` | Return the complete explicit prompt/task and reference metadata |
| `ingest TASK IMAGE` | Snapshot an actual external candidate, then inspect |
| `inspect TASK` | Check an existing candidate |
| `preview TASK NEW_FILE` | Write a labelled candidate snapshot for inspection |
| `review-template TASK NEW_JSON` | Create an unfilled pending observation form |
| `review TASK REPORT` | Record observations for the exact artifact |
| `reject TASK REASON` | Block a checked/reviewed candidate |
| `export TASK NEW_DIRECTORY` | Recheck and publish the reviewed snapshot and final manifest |
| `status TASK` | Read state and artifact/provenance summary |
| `batch-create JSON` | Compile series/member order before generation |
| `batch-inspect BATCH_ID` | Check member identity, reviews, order and decoded-pixel duplicates |
| `recover-export TASK --worker-stopped` | Reconcile a complete delivery after interruption |
| `fail-interrupted TASK --worker-stopped` | Fail an interrupted run without retry |

`create` and `run` accept `--task-id`, `--reference`, `--source-request` and
`--regions`. Strict JSON rejects duplicate keys and nonfinite numbers. Use
`--help` for argument placement. Errors return exit code 2. Technical inspection
success never manufactures a completed review.

The preview's candidate label appears in the CLI response. The image itself is
unchanged, without a watermark. Full check/review records are in the workspace
and reviewed delivery, rather than the concise CLI status response.

## Source-to-target edits

Use the existing design-request schema for source and target. The target adds
`edit.editable`, optional `edit.dependent` and optional explicit `edit.locked`.
Dotted paths use numeric list positions, e.g. `content.awards.0.amount`; bracket
notation and wildcards fail. Parent selectors expand real leaves. The legacy
`background` alias maps to `canvas.background`. Unknown/overlapping selectors fail.

All other fields are locked automatically, even with `locked: []`. Provide
`--source-request source.json`, `--reference source.png` and `--regions regions.json`.
Regions map exactly the changed leaf fields to half-open pixel boxes
`[left, top, right, bottom]`. An amount and its display string may share one box.
Partial overlap, full-canvas coverage, empty regions and unknown fields fail.
Whole-layout or field-structure changes are new designs.

An edit requires actual changed pixels and unchanged pixels outside declared
regions. Every changed field's region must change. These checks do not read text.
The reviewer must compare visible target values and unchanged content. Region
locations are operator-supplied. Measured source reproduction establishes that
the source request and font reproduce the reference pixels; it does not match
each supplied region to the field's measured layout bounds. Inspect those
field/region correspondences and unchanged content explicitly.

The measured backend regenerates the source with the actual font and requires
exact decoded-pixel equality with the reference before rendering the target.
Reference dimensions, ratio and required DPI must match the source contract.
Arbitrary native artwork cannot masquerade as an exact measured edit; use a
reference-aware host provider or import its actual candidate.

## Host-native generation

```python
from gala.backends import CallableBackend
from gala.workflow import Pipeline

pipeline = Pipeline("private-workspace")
run = pipeline.create(request, reference=reference_path)

def authorized_provider(*, prompt, reference_bytes, canvas, task_sha256, output_count):
    # Use the host's actual authorized image service and complete current prompt.
    raw = your_existing_image_service(prompt, reference_bytes, canvas)
    return {"raw": raw, "name": "artwork.png", "task_sha256": task_sha256}

task_id = run["task"]["task_id"]
pipeline.generate(task_id, CallableBackend(authorized_provider))
pipeline.inspect(task_id)
```

`your_existing_image_service` is an integration placeholder, not a bundled API.
No model call occurs until the host implements and authorizes it. Each fresh
request needs a complete nonempty prompt and intended references; omit old QA
reports and unrelated conversation. The library cannot prove a remote provider
isolates context or follows its instructions.

For tools outside Python, use `prepare`, perform generation, then `ingest`.
Provenance remains `import`, not an invented native-generation record. Never
use a null/incomplete prompt as evidence of correct-request provider isolation.

## Review and trust

The template has `decision: pending`, blank reviewer name, null observations and
`not_checked` checks. Open the image first. Record actual observed values, not
expected values copied from the request. Every pass needs a concrete observation.
Acceptance requires agreement with all expected fields and all applicable checks.
Rejection may retain incomplete observations with an explicit reason.

Reviewer kinds are `self`, `human`, `agent`. Built-in records are
`operator_recorded`; identity is `not_authenticated`, independence `not_verified`
and user approval `not_recorded`. Adding a hash cannot change these labels.
Unknown credential fields fail. Authenticated reviewer integration is outside
this local toolkit's guarantees.

An honestly labelled self-review is sufficient where the operator's workflow
permits it; do not force unavailable independent reviewers into ordinary work.
Actual human approval is a separate external fact, never inferred from export,
a score, a signature-shaped string or a synthetic test.

## Ordered batches

Use `create_batch(items, series_id)` before generation. Each item has `request`
and may supply reference/source/regions/task-ID options as for `create`.
The JSON keys are `reference`, `source_request`, `regions` and `task_id`.
The returned `batch_id` addresses an immutable descriptor containing ordered task
IDs and hashes. CLI input is `{"series_id": "example", "items": [...]}`.
Generate and review each member, then inspect the batch. Every member export
rechecks that batch; it cannot skip duplicate or missing-review checks. Metadata
variants with identical decoded pixels fail. No speculative perceptual score
rejects similar approved layouts.

Invalid creation leaves at most compiled drafts, never a delivery. No batch is
claimed visually consistent from hashes; per-member series observations remain
operator-reported. Run member exports sequentially; this is not a distributed
batch-publication transaction.

## Export and recovery

Decoding, hashing, review and export use immutable snapshots. Replacing an
external file cannot silently change an existing task. Blob corruption blocks
inspection/export.

Export reserves a new directory, writes image/evidence, then `manifest.json`.
Caught failures clean up owned files. Process/power failure can leave an incomplete
directory or a complete manifest with DB state `exporting`; no cross-filesystem/DB
atomicity is claimed. After confirming the old worker has stopped, `recover-export`
verifies all files before committing `exported`. If incomplete, retain it for
diagnosis and fail the interrupted run. Do not recover a live worker concurrently.

Workspace owners can rewrite local data/checksums. This is a normal-operation
correctness boundary, not cryptographic protection against those owners.
