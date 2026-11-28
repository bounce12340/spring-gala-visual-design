# v3 defect disposition and architectural scope

This register distinguishes demonstrated software gaps from the limits of
operator-supplied observations. It is not a claim that 51 independent security
vulnerabilities existed or that visual correctness can be proved by unit tests.

| Tracking item | v3 disposition | Observable evidence |
| --- | --- | --- |
| BUG-044 unknown edit paths | Resolve canonical dotted paths against actual source/target leaves | Model negative tests |
| BUG-045 empty lock list | Define locks as the complement of editable/dependent fields | Locked-field change tests |
| BUG-046 reference-name conflict | Reconcile declared filename and snapshot actual bytes | Filename and snapshot tests |
| BUG-047 metadata-only duplicates | Compare decoded RGBA pixels and enforce batch checks at member export | Artifact and batch tests |
| BUG-048 reused custom ID | Enforce uniqueness within a durable workspace; no global registry claim | Store concurrency/restart tests |
| BUG-049 unchanged edit accepted by geometry check | Require source/target changes and bounded pixel regression in Pipeline | Unchanged/outside-region/real measured-edit tests |
| BUG-050 limited language coverage | Flag demonstrated missed phrase; preserve exact exceptions; require actual language observations | Language regression and review gate tests; full linguistic certification remains unavailable |
| BUG-051 caller supplies its own trusted digest | Remove digest-to-approval promotion; all built-in reviews remain operator-recorded | Legacy attestation regression and v3 unknown-credential rejection |

Earlier useful low-level checks remain: content/schema/numerical validation,
measured text, actual font binding, SVG safety, bounded replay and allowlisted
packaging. Their regression tests still run. The brittle Markdown-heading-order
test was replaced by actual lifecycle tests rather than treated as proof of execution.

Independent integration review found two additional issues during this rebuild:
source-reference DPI was not checked against the source contract, and individual
batch exports could skip duplicate checks. Both were reproduced, corrected and
covered by integration tests. Interrupted export recovery also covers concurrent
batch members and engine-version changes.

## Remaining boundaries

- Arbitrary raster/native text is not OCR-certified by pixel change or hashes.
- Region-to-field correspondence outside measured reproduction is operator-supplied.
- A local operator can falsify observations or rewrite storage; checksums do not
  authenticate that operator, reviewer independence or user approval.
- Native provider isolation, style fidelity, cross-platform image quality and
  full Taiwan-language correctness require actual appropriate observations.
- Null/incomplete-prompt native experiments do not establish performance under
  the complete adapter contract. Generated QA scores are not evidence.
- Export has an explicit completion marker and recovery path, not a distributed
  transaction across filesystem, database and batch members.
