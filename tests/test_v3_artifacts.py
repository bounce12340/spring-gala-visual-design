"""Image boundary regressions using small synthetic in-memory images only."""
import importlib.util
import io
from pathlib import Path
import unittest

from PIL import Image, PngImagePlugin

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("gala_artifact_test", ROOT / "scripts/gala/artifacts.py")
artifacts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(artifacts)


def picture(size=(160, 90), color="white", mode="RGB", **options):
    image = Image.new(mode, size, color)
    out = io.BytesIO()
    image.save(out, format="PNG", **options)
    return out.getvalue()


def changed(raw, points):
    with Image.open(io.BytesIO(raw)) as source:
        result = source.convert("RGBA")
    for x, y, value in points:
        result.putpixel((x, y), value)
    out = io.BytesIO()
    result.save(out, format="PNG")
    return out.getvalue()


class ArtifactChecks(unittest.TestCase):
    def test_metadata_does_not_evade_pixel_duplicate_detection(self):
        first = picture()
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("variant", "separate file, identical image")
        second = picture(pnginfo=metadata)
        records = [artifacts.read_image(first, "one.png"), artifacts.read_image(second, "two.png")]
        self.assertNotEqual(records[0]["sha256"], records[1]["sha256"])
        self.assertEqual(records[0]["pixel_sha256"], records[1]["pixel_sha256"])
        with self.assertRaisesRegex(ValueError, "decoded pixels"):
            artifacts.check_batch(records)

    def test_rgb_and_opaque_rgba_have_same_pixel_identity(self):
        a = artifacts.read_image(picture(mode="RGB"), "a.png")
        b = artifacts.read_image(picture(mode="RGBA"), "b.png")
        self.assertEqual(a["pixel_sha256"], b["pixel_sha256"])

    def test_dimensions_are_part_of_pixel_identity(self):
        a = artifacts.read_image(picture(size=(80, 160)), "a.png")
        b = artifacts.read_image(picture(size=(160, 80)), "b.png")
        self.assertNotEqual(a["pixel_sha256"], b["pixel_sha256"])

    def test_exact_file_duplicate_is_rejected(self):
        record = artifacts.read_image(picture(), "a.png")
        with self.assertRaisesRegex(ValueError, "bytes"):
            artifacts.check_batch([record, dict(record, name="b.png")])

    def test_distinct_batch_does_not_claim_visual_verification(self):
        records = [artifacts.read_image(picture(color=color), str(i) + ".png")
                   for i, color in enumerate(("white", "navy"))]
        result = artifacts.check_batch(records)
        self.assertEqual(result["duplicate_check"], "pass")
        self.assertEqual(result["visual_review"], "not_verified")
        self.assertNotIn("delivery_status", result)

    def test_snapshot_is_bytes_and_format_must_match_extension(self):
        with self.assertRaisesRegex(ValueError, "bytes"):
            artifacts.read_image(bytearray(picture()), "a.png")
        with self.assertRaisesRegex(ValueError, "format"):
            artifacts.read_image(picture(), "a.jpg")
        with self.assertRaises(ValueError):
            artifacts.read_image(b"invalid png data", "a.png")

    def test_exif_rotation_is_rejected(self):
        exif = Image.Exif()
        exif[274] = 6
        with self.assertRaisesRegex(ValueError, "orientation"):
            artifacts.read_image(picture(exif=exif), "a.png")

    def test_animation_is_rejected(self):
        out = io.BytesIO()
        Image.new("RGB", (160, 90), "white").save(
            out, format="PNG", save_all=True,
            append_images=[Image.new("RGB", (160, 90), "black")], duration=100)
        with self.assertRaisesRegex(ValueError, "multi-frame"):
            artifacts.read_image(out.getvalue(), "a.png")

    def test_dpi_and_geometry_use_actual_image(self):
        raw = picture(dpi=(300, 300))
        canvas = {"aspect_ratio": "16:9", "width": 160, "height": 90, "dpi": 300}
        record = artifacts.check_image(raw, "a.png", canvas)
        self.assertEqual(record["size"], [160, 90])
        self.assertAlmostEqual(record["dpi"][0], 300, delta=1)
        for wrong in (dict(canvas, dpi=72), dict(canvas, width=320, height=180),
                      dict(canvas, aspect_ratio="4:3")):
            with self.assertRaises(ValueError):
                artifacts.check_image(raw, "a.png", wrong)
        with self.assertRaisesRegex(ValueError, "DPI"):
            artifacts.check_image(picture(), "a.png", canvas)

    def test_subpixel_aspect_rounding_is_accepted(self):
        record = artifacts.check_image(picture(size=(1672, 941)), "a.png", {"aspect_ratio": "16:9"})
        self.assertEqual(record["size"], [1672, 941])

    def test_bounds_are_checked_before_large_decode(self):
        with self.assertRaisesRegex(ValueError, "bounds"):
            artifacts.read_image(picture(size=(10001, 1)), "a.png")
        with self.assertRaisesRegex(ValueError, "small"):
            artifacts.check_image(picture(size=(32, 18)), "a.png", {"aspect_ratio": "16:9"})

    def test_unchanged_edit_and_metadata_only_edit_are_rejected(self):
        raw = picture()
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("updated", "yes")
        for candidate in (raw, picture(pnginfo=metadata)):
            with self.assertRaisesRegex(ValueError, "did not change"):
                artifacts.check_edit(raw, candidate, {"content.title": [10, 10, 70, 40]}, ["content.title"])

    def test_inside_edit_passes_without_content_claim(self):
        raw = picture()
        candidate = changed(raw, [(20, 20, (0, 0, 0, 255))])
        result = artifacts.check_edit(raw, candidate, {"content.title": [10, 10, 70, 40]}, ["content.title"])
        self.assertEqual(result["pixel_regression"], "pass")
        self.assertEqual(result["changed_pixel_count"], 1)
        self.assertEqual(result["expected_content"], "not_verified")
        self.assertNotIn("delivery_status", result)

    def test_alpha_only_edit_is_detected(self):
        raw = picture(mode="RGBA")
        candidate = changed(raw, [(20, 20, (255, 255, 255, 128))])
        result = artifacts.check_edit(raw, candidate, {"title": [10, 10, 70, 40]}, ["title"])
        self.assertEqual(result["changed_pixel_count"], 1)

    def test_changed_pixel_outside_region_is_rejected(self):
        raw = picture()
        candidate = changed(raw, [(20, 20, (0, 0, 0, 255)), (100, 50, (0, 0, 0, 255))])
        with self.assertRaisesRegex(ValueError, "outside"):
            artifacts.check_edit(raw, candidate, {"title": [10, 10, 70, 40]}, ["title"])

    def test_half_open_box_boundary_cannot_escape(self):
        raw = picture()
        candidate = changed(raw, [(70, 20, (0, 0, 0, 255))])
        with self.assertRaisesRegex(ValueError, "outside"):
            artifacts.check_edit(raw, candidate, {"title": [10, 10, 70, 40]}, ["title"])

    def test_each_changed_field_must_change_pixels(self):
        raw = picture()
        candidate = changed(raw, [(20, 20, (0, 0, 0, 255))])
        with self.assertRaisesRegex(ValueError, "required field"):
            artifacts.check_edit(raw, candidate,
                                 {"title": [10, 10, 70, 40], "notice": [80, 50, 140, 80]},
                                 ["title", "notice"])

    def test_dependent_fields_can_share_exact_region(self):
        raw = picture()
        candidate = changed(raw, [(20, 20, (0, 0, 0, 255))])
        result = artifacts.check_edit(raw, candidate,
                                      {"amount": [10, 10, 70, 40], "amount_text": [10, 10, 70, 40]},
                                      ["amount", "amount_text"])
        self.assertEqual(result["pixel_regression"], "pass")

    def test_ambiguous_overlap_and_locked_overlap_are_rejected(self):
        raw = picture()
        candidate = changed(raw, [(20, 20, (0, 0, 0, 255))])
        with self.assertRaisesRegex(ValueError, "overlapping"):
            artifacts.check_edit(raw, candidate,
                                 {"title": [10, 10, 70, 40], "notice": [30, 20, 80, 50]},
                                 ["title", "notice"])
        with self.assertRaisesRegex(ValueError, "locked"):
            artifacts.check_edit(raw, candidate, {"title": [10, 10, 70, 40]}, ["title"],
                                 {"notice": [30, 20, 80, 50]})

    def test_single_and_collective_full_canvas_regions_are_rejected(self):
        raw = picture()
        candidate = changed(raw, [(20, 20, (0, 0, 0, 255))])
        with self.assertRaisesRegex(ValueError, "full-canvas"):
            artifacts.check_edit(raw, candidate, {"title": [0, 0, 160, 90]}, ["title"])
        with self.assertRaisesRegex(ValueError, "collectively"):
            artifacts.check_edit(raw, candidate,
                                 {"title": [0, 0, 80, 90], "notice": [80, 0, 160, 90]},
                                 ["title", "notice"])

    def test_invalid_regions_and_missing_fields_are_rejected(self):
        raw = picture()
        candidate = changed(raw, [(20, 20, (0, 0, 0, 255))])
        for regions, fields in (({}, ["title"]), ({"wrong": [10, 10, 70, 40]}, ["title"]),
                                ({"title": [10, 10, 170, 40]}, ["title"]),
                                ({"title": [10, 10, 70, 40]}, ["title", "title"]),
                                ({"title": [10.0, 10, 70, 40]}, ["title"])):
            with self.assertRaises(ValueError):
                artifacts.check_edit(raw, candidate, regions, fields)

    def test_edit_dimensions_must_not_change(self):
        with self.assertRaisesRegex(ValueError, "dimensions"):
            artifacts.check_edit(picture(), picture(size=(320, 180)), {"title": [10, 10, 70, 40]}, ["title"])


if __name__ == "__main__":
    unittest.main()
