# v3.0.0 verification

Date: 2026-11-28 (Asia/Taipei). Baseline: v2.4 main commit
`48f2e7350334d791ac120abfa10725e2faa232d9`.

## Executed local checks

| Check | Observed result |
| --- | --- |
| Full unittest discovery | 235 tests passed, 0 skipped; 35.027 seconds |
| Existing low-level regression coverage | 118 retained behavior tests; one heading-order test replaced by runtime coverage |
| New v3 coverage | 117 tests across 7 modules |
| Repository/skill structural validation | Passed |
| skill-creator quick validator | Passed |
| Extracted ZIP smoke workflow | Passed; no imports from the source checkout |
| Extracted real render | One 1600 × 900 PNG; task stopped at checked |
| Extracted unfilled review | Pending, null observed fields, not_checked observations |
| Extracted unreviewed export | Blocked; no delivery directory |
| Independent documentation forward-test | Actual create/render/preview/review/export CLI flow completed |
| Native image-provider generation | Not performed in this reconstruction |

Runtime: Python 3.12.14, Pillow 13.0.0, fontTools 4.61.1, CairoSVG 2.9.1,
jsonschema 4.26.0. Measured rendering used the installed Noto Serif CJK TC Bold
font collection face at index 3. No font file is included in the package.

The seven new test modules cover artifacts (22), model contracts (27), local
store/concurrency (17), workflow integration (19), CLI subprocesses (11), batch
and recovery (12), and demonstrated regressions/provider contract (9).

The public package has 113 explicitly allowlisted entries. A build is compared
with a second build for reproducibility by the test suite. Release-asset hashes
are reported outside the ZIP to avoid a self-referential package hash.

## What the integration tests actually establish

- Generated, inspected, reviewed and exported bytes remain bound to one task.
- Correct dimensions alone do not authorize a wrong-topic or unreviewed candidate.
- Wrong observed values, stale task/artifact bindings, missing checks, explicit
  rejection and caller-supplied credential fields block reviewed export.
- External file replacement cannot mutate stored task/reference snapshots;
  corrupted stored blobs block inspection or export.
- Source-to-target edits reject unknown fields, no-ops, unauthorized changes,
  unchanged images and pixels outside declared regions.
- A real measured source/title-edit run reproduced source pixels, passed bounded
  regression and exported exactly its reviewed candidate.
- Batch members cannot bypass whole-batch checks through individual export.
  Metadata-only duplicates, missing/rejected members and reordered descriptors fail.
- Concurrent claims, interrupted exports, partial/tampered deliveries, engine
  upgrades and concurrent batch recovery have explicit tested behavior.

Most accepted review records in automated tests are deliberately synthetic. They
exercise control flow; they are not evidence that a person or native model read
those images. This distinction is preserved in fixture labels and output records.

## Actual visual/documentation forward-test

A separate agent followed the published CLI instructions in a fresh temporary
workspace, opened the generated game graphic, compared its title, stage, 8/4
counts, three rules and footer, and recorded an explicitly labelled self-review.
The root agent also opened the actual image. It was readable at the inspected
1600 × 900 size, used the expected ivory background and restrained borders, and
contained the stated fictional content without a QA-report graphic.

Artifact SHA-256:
`29be624094f6f834b66a2b64446c6bb86546a5d3f9e1ca73a3a31e62017dd473`

The export contained the five documented files. Its manifest retained
`review_kind: self`, `reviewer_identity: not_authenticated`,
`independence: not_verified`, and `user_approval: not_recorded`.
This is one observed measured-renderer example, not general visual certification.

## Independent review and limits

Independent code review reproduced and closed two integration gaps during the
rebuild: source-reference DPI mismatch and bypass of batch checks through member
export. Recovery was then exercised against completed/partial/tampered exports,
engine-version changes and two interrupted batch workers.

The GitHub Actions configuration runs the suite and extracted-package smoke on
Python 3.10 and 3.12. Its per-commit run results are recorded in GitHub Actions;
they are distinct from the local measurements above.

No native model, paid provider, real event data or private original artwork was
used for public test fixtures. No blanket claim is made about OCR, Taiwan-language
completeness, model context isolation, source-to-region truth, independent reviewer
authentication or user approval. See [defect disposition](defect-disposition-v3.md)
and [workflow](../references/workflow-v3.md) for the operating boundaries.
