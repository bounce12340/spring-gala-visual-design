"""A single compatibility boundary around the existing measured renderers."""

from functools import lru_cache
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=None)
def module(name):
    allowed = {"validate-content", "language-review", "task-gate", "render-adaptive",
               "render-layered", "evaluate-quality"}
    if name not in allowed:
        raise ValueError("Unknown legacy component")
    spec = importlib.util.spec_from_file_location("gala_legacy_" + name.replace("-", "_"),
                                                ROOT / "scripts" / (name + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result
