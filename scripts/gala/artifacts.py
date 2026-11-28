"""Checks over immutable image bytes; no visual or delivery certification.

The pixel digest is over decoded RGBA samples and dimensions. It deliberately
ignores container metadata, but is not a perceptual or colour-managed comparison.
"""
from __future__ import annotations

import hashlib
import io
import math
from pathlib import PurePath
import re
import warnings
from fractions import Fraction
from typing import Any

from PIL import Image, ImageChops, ImageDraw, UnidentifiedImageError

MAX_BYTES = 64 * 1024 * 1024
MAX_PIXELS = 45_000_000
MAX_DIMENSION = 10_000


def _decode(raw: bytes) -> tuple[Image.Image, dict[str, Any]]:
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_BYTES:
        raise ValueError("Image must be nonempty bytes within the 64 MiB limit")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as image:
                if image.format not in {"PNG", "JPEG"}:
                    raise ValueError("Only PNG and JPEG images are supported")
                if getattr(image, "n_frames", 1) != 1:
                    raise ValueError("Animated or multi-frame images are not supported")
                width, height = image.size
                if (min(width, height) < 1 or max(width, height) > MAX_DIMENSION
                        or width * height > MAX_PIXELS):
                    raise ValueError("Image dimensions exceed supported bounds")
                # Never compare raw coordinates against a rotated viewer presentation.
                if image.getexif().get(274, 1) != 1:
                    raise ValueError("Apply EXIF orientation before submitting this image")
                dpi = image.info.get("dpi")
                if dpi is not None:
                    if (not isinstance(dpi, (tuple, list)) or len(dpi) != 2
                            or any(isinstance(v, bool) or not isinstance(v, (int, float))
                                   or not math.isfinite(v) or v <= 0 for v in dpi)):
                        raise ValueError("Malformed image DPI metadata")
                    dpi = [float(value) for value in dpi]
                image.load()
                pixels = image.convert("RGBA")
                metadata = {"sha256": hashlib.sha256(raw).hexdigest(),
                            "size": [width, height], "format": image.format,
                            "dpi": dpi, "byte_size": len(raw)}
    except (OSError, SyntaxError, UnidentifiedImageError,
            Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("Invalid or unsafe image data") from exc
    digest = hashlib.sha256()
    digest.update(b"gala-rgba-v1\0")
    digest.update(width.to_bytes(4, "big") + height.to_bytes(4, "big"))
    digest.update(pixels.tobytes())
    metadata["pixel_sha256"] = digest.hexdigest()
    return pixels, metadata


def read_image(raw: bytes, name: str) -> dict[str, Any]:
    """Inspect exactly the supplied byte snapshot, including its file extension."""
    if (not isinstance(name, str) or not name.strip() or "\x00" in name
            or "/" in name or "\\" in name):
        raise ValueError("Image name must be a nonblank basename")
    image, record = _decode(raw)
    image.close()
    suffixes = {"PNG": {".png"}, "JPEG": {".jpg", ".jpeg"}}
    if PurePath(name).suffix.lower() not in suffixes[record["format"]]:
        raise ValueError("Image extension does not match decoded format")
    return {"name": name, **record}


def check_image(raw: bytes, name: str, canvas: dict[str, Any]) -> dict[str, Any]:
    """Check export geometry and metadata, without claiming text or visual QA."""
    record = read_image(raw, name)
    width, height = record["size"]
    if min(width, height) < 64:
        raise ValueError("Image is too small for a usable export")
    ratio = canvas.get("aspect_ratio")
    if not isinstance(ratio, str) or not re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", ratio):
        raise ValueError("A positive aspect ratio is required")
    a, b = map(int, ratio.split(":"))
    if (abs(Fraction(width) - Fraction(height * a, b)) > 1
            and abs(Fraction(height) - Fraction(width * b, a)) > 1):
        raise ValueError("Actual aspect ratio mismatch")
    if ("width" in canvas) != ("height" in canvas):
        raise ValueError("Both canvas dimensions must be supplied together")
    if "width" in canvas:
        expected = (canvas["width"], canvas["height"])
        if any(type(value) is not int or value < 1 for value in expected):
            raise ValueError("Canvas dimensions must be positive integers")
        if (width, height) != expected:
            raise ValueError("Actual dimensions mismatch")
    if "dpi" in canvas:
        expected_dpi = canvas["dpi"]
        if (isinstance(expected_dpi, bool) or not isinstance(expected_dpi, (int, float))
                or not math.isfinite(expected_dpi) or expected_dpi <= 0):
            raise ValueError("Canvas DPI must be positive and finite")
        if record["dpi"] is None or any(abs(value - expected_dpi) > 1 for value in record["dpi"]):
            raise ValueError("Actual DPI mismatch")
    return record


def check_batch(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Reject exact file or decoded-pixel duplicates, including metadata variants."""
    if not isinstance(records, list) or not records:
        raise ValueError("A nonempty list of artifact records is required")
    for field in ("sha256", "pixel_sha256"):
        values = [record.get(field) if isinstance(record, dict) else None for record in records]
        if any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
               for value in values):
            raise ValueError("Invalid artifact digest: " + field)
        if len(set(values)) != len(values):
            raise ValueError("Duplicate output " + ("bytes" if field == "sha256" else "decoded pixels"))
    return {"duplicate_check": "pass", "artifact_count": len(records),
            "comparison": "exact_decoded_rgba", "visual_review": "not_verified"}


def _box(value: Any, size: tuple[int, int], label: str) -> tuple[int, int, int, int]:
    if (not isinstance(value, (list, tuple)) or len(value) != 4
            or any(type(v) is not int for v in value)):
        raise ValueError("Region must contain four integer coordinates: " + label)
    x0, y0, x1, y1 = value
    if not (0 <= x0 < x1 <= size[0] and 0 <= y0 < y1 <= size[1]):
        raise ValueError("Region is outside the image or empty: " + label)
    if (x0, y0, x1, y1) == (0, 0, *size):
        raise ValueError("A full-canvas edit region is not bounded")
    return x0, y0, x1, y1


def _overlaps(a: tuple[int, ...], b: tuple[int, ...]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _difference_mask(before: Image.Image, after: Image.Image) -> Image.Image:
    # RGBA.getbbox historically ignored RGB changes when alpha did not change.
    # Fold all four bands into a single-channel mask before inspecting bounds.
    channels = ImageChops.difference(before, after).split()
    result = channels[0]
    for channel in channels[1:]:
        result = ImageChops.lighter(result, channel)
    return result.point(lambda value: 255 if value else 0)


def check_edit(reference_raw: bytes, candidate_raw: bytes,
               regions: dict[str, list[int]], changed_fields: list[str],
               locked_regions: dict[str, list[int]] | None = None) -> dict[str, Any]:
    """Prove a nonempty pixel change is bounded by the declared field regions.

    Region correctness and intended text require separate observation. Coordinates
    use half-open pixel boxes [left, top, right, bottom]. Dependent fields may share
    exactly the same box, but partially overlapping editable boxes are ambiguous.
    """
    if (not isinstance(changed_fields, list) or not changed_fields
            or any(not isinstance(field, str) or not field.strip() for field in changed_fields)
            or len(set(changed_fields)) != len(changed_fields)):
        raise ValueError("Distinct changed field names are required")
    if not isinstance(regions, dict) or set(regions) != set(changed_fields):
        raise ValueError("Edit regions must exactly cover the changed fields")
    if locked_regions is None:
        locked_regions = {}
    if not isinstance(locked_regions, dict):
        raise ValueError("Locked regions must be a mapping")
    if set(regions) & set(locked_regions):
        raise ValueError("A field cannot have both editable and locked regions")
    before, before_record = _decode(reference_raw)
    after, after_record = _decode(candidate_raw)
    try:
        if before.size != after.size:
            raise ValueError("An edit must preserve image dimensions")
        boxes = {field: _box(value, before.size, field) for field, value in regions.items()}
        locks = {field: _box(value, before.size, field) for field, value in locked_regions.items()}
        unique_boxes = list(set(boxes.values()))
        for i, box in enumerate(unique_boxes):
            if any(_overlaps(box, other) for other in unique_boxes[i + 1:]):
                raise ValueError("Partially overlapping edit regions are ambiguous")
            if any(_overlaps(box, locked) for locked in locks.values()):
                raise ValueError("An editable region overlaps a locked region")
        allowed = Image.new("L", before.size, 0)
        drawing = ImageDraw.Draw(allowed)
        for x0, y0, x1, y1 in unique_boxes:
            drawing.rectangle((x0, y0, x1 - 1, y1 - 1), fill=255)
        if ImageChops.invert(allowed).getbbox() is None:
            raise ValueError("Edit regions collectively cover the full canvas")
        difference = _difference_mask(before, after)
        if difference.getbbox() is None:
            raise ValueError("The edit did not change any decoded pixels")
        if ImageChops.subtract(difference, allowed).getbbox() is not None:
            raise ValueError("Pixels outside the allowed edit regions changed")
        for field, box in boxes.items():
            if difference.crop(box).getbbox() is None:
                raise ValueError("No pixel change in required field region: " + field)
        return {"pixel_regression": "pass", "changed_fields": list(changed_fields),
                "reference_sha256": before_record["sha256"],
                "artifact_sha256": after_record["sha256"],
                "changed_pixel_count": difference.histogram()[255],
                "outside_regions_unchanged": True,
                "expected_content": "not_verified", "visual_review": "not_verified"}
    finally:
        before.close()
        after.close()
