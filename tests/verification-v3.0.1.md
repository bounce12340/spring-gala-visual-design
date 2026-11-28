# Skill revalidation — v3.0.1

Date: 2026-11-28 (Asia/Taipei).

## Scope and findings

This pass read the actually saved standalone skill, the public v3.0.0 release
assets and the source checkout. The saved body matched the published standalone
after excluding its terminal newline. The downloaded release ZIP matched a fresh
local build. A new baseline run passed all 235 tests with zero skips.

Instruction review found two issues that the runtime suite did not establish:

1. The standalone text contained no HTTP(S) resource locator even though it
   required a separately distributed runtime, schema and omitted references.
2. The edit documentation implied that reproducing source pixels established
   field-to-region correspondence. The runtime does not match caller-supplied
   region coordinates to measured field bounds.

The patch adds version-pinned package, source, schema and resource links, and
narrows the region guarantee. It does not alter rendering, review or export
semantics. Historical v3.0.0 results remain in their original report.

## Pre-publication patch validation

| Check | Observed result |
| --- | --- |
| Repository structural validation | Pass |
| skill-creator frontmatter/scaffold validation | Pass |
| Full Python test suite | 238 passed, zero skips; 34.818 seconds |
| New standalone resource regressions | Three tests passed within the full suite |
| Standalone links | 11 distinct links; no unresolved relative resource links |
| Deterministic package build | Pass; 114 allowlisted entries |
| Extracted-package workflow | One actual measured 1600 x 900 PNG; imports from the extracted package only |
| Review/export boundary | Review remained pending with null observations; unreviewed export was blocked |

The first patch test run detected a CLI test that hardcoded the old release
number. Its expectation now reads the authoritative engine version; the final
full suite passed. Package tests resolve all converted links to their intended
versioned source and packaged resource, and cover relative paths, fragments,
external links, and absent/excluded resources. Network availability of the newly
published release is a separate post-publication check.

## Independent operator case

A separate agent received the saved v3.0.0 skill, the actual release ZIP, a real
Noto Serif CJK TC Bold font (TTC face 3), and a fictional request for a 1600 x 900
ivory, blue and gold prize card. Requested copy was exactly:

- `測試關卡`
- `團體獎`
- `NT$12,345`

The operator read the packaged code and found that the built-in measured renderer
rejects nonempty style requests and uses fixed purple prize colors. These were
code observations, not claimed failed generation attempts. The operator used the
documented create/prepare/ingest route with a separate local Pillow renderer,
then opened the actual image and a thumbnail before recording a self-review.
The final state was `exported`, with byte-identical preview and delivery.

Actual PNG: 1600 x 900, 55,950 bytes; SHA-256:
`b9dbbde8a6c4218c43b1f10b554c7ee50bc96b95efbba59ea95e2e5e015c4bbd`.

The root agent also opened the final PNG. The delivery retained import provenance,
`review_kind: self`, unauthenticated reviewer identity, unverified independence
and `user_approval: not_recorded`. No native image provider was used. This case
establishes the tested local workflow and visible copy, not general aesthetic
quality or a native-provider benchmark.

## Evidence boundaries

The Python tests check observable software behavior, including synthetic review
fixtures. They do not authenticate visual observations. Source reproduction
does not independently establish caller-supplied edit-region correspondence.
The operator case covers one fictional card; actual user artwork, arbitrary
native reference matching, complete linguistic certification and user approval
remain separate evidence requirements.
