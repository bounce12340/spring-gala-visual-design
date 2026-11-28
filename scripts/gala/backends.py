"""Explicit candidate backends. They do not approve their own artwork."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
import hashlib

from .artifacts import read_image
from .legacy import module
from .model import canonical, loads


@dataclass(frozen=True)
class GenerationInput:
    task_json: bytes
    reference_bytes: bytes | None = None

    @property
    def task(self):
        # Return a new object so provider-side mutation cannot rewrite the task.
        return loads(self.task_json)


@dataclass(frozen=True)
class Candidate:
    raw: bytes
    name: str
    task_sha256: str
    metadata: dict = field(default_factory=dict)


class MeasuredBackend:
    """Reuse all eight adaptive layouts and actual font measurements.

    Edits are supported only when regenerating the source with this same renderer
    and font exactly reproduces the reference pixels. Native references must use
    an explicitly supplied reference-aware backend instead.
    """
    name = "measured-adaptive"

    def __init__(self, font, font_index=0):
        self.font = Path(font)
        self.font_index = font_index

    def generate(self, payload):
        task = payload.task
        renderer = module("render-adaptive")
        face = renderer.L.FontFace(self.font, self.font_index)

        def render(request):
            request = loads(canonical(request))
            request.pop("edit", None)
            return renderer.render(renderer.G.compile_task(request), face)

        metadata = {"method": "deterministic_renderer", "font": {
            "sha256": face.sha256, "index": self.font_index,
            "family": face.family, "style": face.style},
            "source_correspondence": "not_applicable", "native_generation": False}
        if task["reference"]:
            if not task["edit_plan"]:
                raise ValueError("Measured backend cannot imitate an arbitrary style reference")
            before, before_layout = render(task["source_request"])
            source = read_image(before, "source.png")
            actual = read_image(payload.reference_bytes, task["reference"]["name"])
            if source["pixel_sha256"] != actual["pixel_sha256"]:
                raise ValueError("Reference pixels do not match the measured source request and font")
            metadata.update(source_correspondence="exact_decoded_pixels", source_layout=before_layout)
        raw, layout = render(task["request"])
        if hashlib.sha256(self.font.read_bytes()).hexdigest() != face.sha256:
            raise ValueError("Font changed during rendering")
        metadata["layout"] = layout
        return Candidate(raw, "artwork.png", task["task_sha256"], metadata)


class ImportBackend:
    """Import an actual externally generated candidate; never call it a model run."""
    name = "imported-candidate"

    def __init__(self, path):
        self.path = Path(path)

    def generate(self, payload):
        from .workflow import read_snapshot
        raw = read_snapshot(self.path)
        return Candidate(raw, self.path.name, payload.task["task_sha256"],
                         {"method": "import", "native_generation": "not_verified"})


class CallableBackend:
    """Host integration for an authorized native provider with a fresh request.

    The host receives only explicit task data, never conversation history. The
    adapter cannot prove how a remote provider uses or isolates that data.
    """
    def __init__(self, provider: Callable, name="host-provider"):
        if not callable(provider) or not isinstance(name, str) or not name.strip():
            raise ValueError("An explicit callable provider and name are required")
        self.provider, self.name = provider, name

    def generate(self, payload):
        task = payload.task
        result = self.provider(prompt=task["prompt"], reference_bytes=payload.reference_bytes,
                               canvas=loads(canonical(task["request"]["canvas"])),
                               task_sha256=task["task_sha256"], output_count=1)
        if not isinstance(result, dict) or set(result) != {"raw", "name", "task_sha256"}:
            raise ValueError("Provider must return raw bytes, name and task_sha256")
        return Candidate(result["raw"], result["name"], result["task_sha256"],
                         {"method": "host_provider", "provider_isolation": "not_verified"})
