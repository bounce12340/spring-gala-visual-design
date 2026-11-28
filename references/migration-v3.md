# Migration to v3

v3 is an architectural change, not another optional v2 gate. Assets, the content
schema and measured renderers remain. Use `scripts/gala.py` / `Pipeline` for new work.

| v2 concept | v3 behavior |
| --- | --- |
| Independent compile/check/review calls | A persistent workflow owns required execution order |
| Editable strings without source content | Source request, actual reference and resolved fields |
| Empty explicit locks | All other fields remain locked |
| `background` shorthand | Normalized to `canvas.background` |
| Custom task ID | Unique within one workspace, not globally |
| File hash duplicate check | File plus decoded RGBA pixel identity with dimensions |
| Caller-supplied trusted digest | Correspondence only, never reviewer authentication |
| Legacy attestation `delivery_status: pass` | `not_verified`; use a labelled reviewed export |
| output_count > 1 | One-image tasks in an ordered batch |
| Release version as compatibility key | Wire schema_version separate from engine provenance |
| Reused review after re-render | New run and fresh artifact-bound observations |

The old APIs remain low-level diagnostics. Their legacy envelopes still use
`skill_version`; they do not automatically become v3 tasks. Recompile original
requests into a new workspace. Historical reports remain historical evidence.

Bounded editing keeps field structure and canvas fixed. Added awards, changed
layout or a redesigned canvas are new designs with references, not pixel-locked
edits. Arbitrary native references require an appropriate backend; measured
rendering fails if it cannot reproduce original pixels.

Language lint remains conservative. The demonstrated phrase `欢迎大家进入会场`
is now flagged; `歡迎大家進入會場` is valid. This small regression fix is not a
complete Taiwan-language checker. Actual visible language review is still required.

Earlier native experiments with missing/null prompts are inconclusive about a
correct provider request. Do not use their generated QA graphics or scores as
evidence. The standalone skill embeds current workflow/design guidance only;
historical v2 notes stay available for migration without competing instructions.
