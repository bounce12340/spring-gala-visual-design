---
name: spring-gala-visual-design
description: Create and revise corporate gala graphics, including game rules, prize announcements, event flows and food queue signs. Use for 年會、春酒、尾牙、抽獎、頒獎、遊戲規則、領取動線 and matching an approved gala graphic.
metadata:
  version: "3.0.1"
  language: zh-TW
---
# Spring Gala Visual Design System

Create elegant, playful and readable artwork with exact user-supplied content.
Use the user's requested language; default visible copy and conversation to
Traditional Chinese for Taiwan. Never invent amounts, rules, event facts or
approval. Explicit current requirements override the design defaults below.

## Design defaults

Warm ivory, restrained champagne gold, soft shading, low decoration density and
Ming-style typography. Use a real licensed font for measured text; disclose a
substitute when the specified font is unavailable. Prefer wine/gold for individual
prizes and blue/gold for team prizes. Avoid unrequested laurels, exclamation
bursts, waves, ribbons, excessive sparkle and seasonal imagery. Prioritize
information over illustrations. Keep confirmed backgrounds and untouched elements
stable when revising a graphic.

Read [design-system](references/design-system.md) for styling,
[templates](references/templates.md) to choose a layout, and
[preferences](references/preferences-and-anti-patterns.md) when matching a series.
Do not load the entire reference directory for an ordinary task.

## One workflow, distinct evidence

When the Python runtime is available, use `scripts/gala.py` or
`gala.workflow.Pipeline`. This is the maintained v3 orchestration path. The older
scripts remain individual validators/renderers; their output is a candidate or a
diagnostic, not an alternative approval path. Read
[Workflow v3](references/workflow-v3.md) for executable commands and the API.

1. **Compile the current request.** Specify exact text, numerical values, order,
   direction, canvas and output count. Store one image per task. Snapshot actual
   reference bytes. For a batch, compile the intended order before generating.
   Keep annual facts separate from reusable design preferences.
2. **Generate a candidate.** Select an explicit backend suited to the requested
   fidelity. Measured rendering is useful for exact text; native generation is
   useful for illustration. Do not silently substitute a simplified renderer for
   a requested reference match. A native host must pass the complete nonempty
   current prompt and only intended references. Never use a null prompt as an
   isolation test. The adapter alone cannot prove provider isolation.
3. **Inspect the actual output.** Check the same bytes that will be reviewed and
   exported: format, dimensions, aspect ratio, DPI and, for edits, changed pixels
   and locked regions. A technical pass says nothing about the correctness of
   visible words or design quality. Preview the actual image.
4. **Record observations.** Compare visible content against every required field;
   inspect legibility, layout, style, language and applicable reference/series
   consistency. Record the actual reviewer and evidence for that exact task and
   artifact. A single agent may perform an honestly labelled self-review. Do not
   fill a review from expected values without inspecting the output. Missing or
   failed observations block a reviewed export; an unreviewed preview remains a
   clearly labelled candidate.
5. **Export the reviewed snapshot.** Export rechecks stored bytes and evidence,
   then writes the image, task, checks, review and final manifest. Batch members
   must also pass the compiled batch's order, membership, review and duplicate
   checks. A recorded review is not authenticated identity, independent
   certification or user approval. Record approval only when actually received.

If the host lacks this runtime, use the same distinctions in the design work and
state which checks were performed. Do not claim the Python pipeline ran. A
text-only environment can provide a specification, not a rendered artifact.

## Edits

Require the source image and source structured content as well as the desired
target. Resolve actual field paths. The complement of editable/dependent fields
is locked automatically; an empty explicit lock list does not unlock everything.
Reject unknown paths, no-op edits, conflicting reference names, unauthorized
content changes and unbounded pixel regions. Structural/layout changes are new
designs rather than bounded edits. The measured backend accepts an edit only if
it can reproduce the source pixels with the same renderer and font; arbitrary
native artwork requires a reference-aware provider and actual visual review.

Changed pixels do not prove the new text is correct. Compare visible target
values separately. A new candidate requires a new run and new review; never reuse
an old acceptance record. See [migration](references/migration-v3.md) for v2 input
and path compatibility.

## Delivery and limits

Normally present the requested graphic and material limitations concisely.
Provide a detailed audit only when requested or needed to explain a failure.
Do not turn internal implementation details into event signage. A flat PNG is
not layered/editable; a static video placeholder does not play video. Keep print
proportions and disclose source-resolution limits when enlarging.

Language lint is diagnostic, not complete linguistic certification. Preserve
explicit quotations and exact path/text/reason exceptions; never silently rewrite
the user's wording. Use [native benchmark protocol](references/native-generation-benchmark.md)
only for an actual benchmark. Unit tests, synthetic reviews, deterministic
rendering and native generation are different evidence and must stay distinct.

Keep private event data, original artwork, fonts and run workspaces out of public
packages. Public examples and automated fixtures must be fictional. This skill
does not itself authorize publishing user materials or using paid services.
