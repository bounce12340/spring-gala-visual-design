# Executable workflow

Use `gala.py` / `gala.workflow.Pipeline` for new managed runs. Read
[Workflow v3](../references/workflow-v3.md) for commands, review requirements,
batches, native integration and recovery. `run` stops at a checked candidate;
it never fills its own review.

## Retained lower-level tools

| Tool | Scope |
| --- | --- |
| `validate-content.py` | Structured request and conservative language checks |
| `render-adaptive.py` | Eight measured candidate layouts |
| `render-layered.py` | Fixed layered prize/game candidates with actual fonts |
| `render-template.py` | Simple SVG fields, without full font measurement |
| `replay-master.py` | Exact raster reuse and supplied bounded patches |
| `normalize-print.py` | Proportional print letterboxing and DPI |
| `evaluate-quality.py` | Diagnostic scoring of claims, without image inspection |
| `task-gate.py`, `generation-adapter.py` | Legacy interfaces, not managed v3 delivery |
| `validate-skill.py`, `build-package.py` | Structure and deterministic allowlisted packaging |

These tools retain their limits. A legacy attestation digest is now `bound` with
`delivery_status: not_verified`; it cannot establish independent review. v3 does
not require a PKI service or cloud registry.

```sh
python -m unittest discover -s tests -p 'test_*.py' -v
```

Automated review fixtures are synthetic. They test control flow and evidence
binding, not visual truth, real native generation or user approval.
