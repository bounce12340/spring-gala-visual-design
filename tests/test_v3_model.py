"""Contract and bounded-edit invariants, using fictional content only."""
import copy
import io
from pathlib import Path
import sys
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from gala import artifacts, model


def request(title="活動公告"):
    return {"template": "event-cover", "canvas": {"aspect_ratio": "16:9"},
            "content": {"title": title}, "constraints": {"output_count": 1}}


def reference():
    out = io.BytesIO()
    Image.new("RGB", (1600, 900), "white").save(out, format="PNG")
    return artifacts.read_image(out.getvalue(), "source.png")


def title_edit():
    source = request("活動公告")
    target = request("集合提醒")
    target["edit"] = {"editable": ["content.title"]}
    return source, target, {"content.title": [100, 100, 800, 300]}


def prize_edit():
    source = {"template": "prize-announcement", "canvas": {"aspect_ratio": "16:9"},
              "content": {"title": "團體獎", "awards": [{"rank": "冠軍", "amount": 11000,
                                                              "amount_text": "$11,000"}]},
              "constraints": {"output_count": 1}}
    target = copy.deepcopy(source)
    target["content"]["awards"][0].update(amount=12000, amount_text="$12,000")
    target["edit"] = {"editable": ["content.awards.0.amount"],
                      "dependent": ["content.awards.0.amount_text"]}
    regions = {field: [300, 250, 1200, 500]
               for field in ("content.awards.0.amount", "content.awards.0.amount_text")}
    return source, target, regions


class ModelContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = reference()

    def compile_edit(self, source=None, target=None, regions=None, ref=None):
        default_source, default_target, default_regions = title_edit()
        return model.compile_task(target if target is not None else default_target,
                                  source_request=source if source is not None else default_source,
                                  regions=regions if regions is not None else default_regions,
                                  reference=ref if ref is not None else self.reference)

    def test_normalized_defaults_are_explicit_without_mutating_input(self):
        original = request()
        before = copy.deepcopy(original)
        task = model.compile_task(original)
        self.assertEqual(original, before)
        normalized = task["request"]
        self.assertEqual(normalized["canvas"], {"aspect_ratio": "16:9", "width": 1600,
                                                "height": 900, "background": "#FBF6EA"})
        self.assertEqual(normalized["language"]["locale"], "zh-TW")
        self.assertFalse(normalized["constraints"]["allow_extra_text"])
        self.assertTrue(normalized["constraints"]["verify_all_numbers"])
        self.assertNotIn("year", normalized)
        model.validate_task(task)

    def test_one_artifact_per_task(self):
        value = request()
        value["constraints"]["output_count"] = 2
        with self.assertRaisesRegex(ValueError, "One artifact"):
            model.compile_task(value)

    def test_invalid_task_ids_do_not_become_workspace_paths(self):
        for task_id in ("../escape", "name/child", "space id", "a" * 101, 123):
            with self.subTest(task_id=task_id), self.assertRaises(ValueError):
                model.compile_task(request(), task_id=task_id)

    def test_missing_source_or_reference_cannot_compile_an_edit(self):
        source, target, regions = title_edit()
        for kwargs in ({"source_request": source, "regions": regions},
                       {"reference": self.reference, "regions": regions}):
            with self.assertRaisesRegex(ValueError, "source structured request"):
                model.compile_task(target, **kwargs)

    def test_empty_explicit_locks_default_to_complement(self):
        source, target, regions = title_edit()
        target["edit"]["locked"] = []
        task = self.compile_edit(source, target, regions)
        plan = task["edit_plan"]
        self.assertEqual(plan["changed_fields"], ["content.title"])
        self.assertNotIn("content.title", plan["locked_fields"])
        self.assertIn("canvas.background", plan["locked_fields"])
        self.assertIn("template", plan["locked_fields"])
        self.assertIn("constraints.output_count", plan["locked_fields"])

    def test_legacy_background_alias_maps_to_real_field(self):
        source, target, regions = title_edit()
        target["edit"]["locked"] = ["background"]
        task = self.compile_edit(source, target, regions)
        self.assertEqual(task["request"]["edit"]["locked"], ["canvas.background"])
        self.assertIn("canvas.background", task["edit_plan"]["locked_fields"])

    def test_unknown_field_selectors_are_rejected(self):
        for group in ("editable", "dependent", "locked"):
            source, target, regions = title_edit()
            target["edit"][group] = ["content.missing"]
            with self.subTest(group=group), self.assertRaisesRegex(ValueError, "Unknown field"):
                self.compile_edit(source, target, regions)

    def test_dot_index_path_and_amount_display_dependency(self):
        source, target, regions = prize_edit()
        task = self.compile_edit(source, target, regions)
        self.assertEqual(task["edit_plan"]["editable_fields"], ["content.awards.0.amount"])
        self.assertEqual(task["edit_plan"]["dependent_fields"], ["content.awards.0.amount_text"])
        self.assertEqual(task["edit_plan"]["changed_fields"], sorted(regions))
        self.assertIn("content.awards.0.rank", task["edit_plan"]["locked_fields"])
        model.validate_task(task)

    def test_bracket_wildcard_and_noncanonical_indices_are_rejected(self):
        for field in ("content.awards[0].amount", "content.awards.00.amount",
                      "content.awards.-1.amount", "content.awards.*.amount", "/content/awards/0/amount"):
            source, target, regions = prize_edit()
            target["edit"]["editable"] = [field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.compile_edit(source, target, regions)

    def test_parent_selector_expands_existing_leaves(self):
        source, target, regions = prize_edit()
        target["edit"] = {"editable": ["content.awards.0"]}
        task = self.compile_edit(source, target, regions)
        self.assertEqual(set(task["edit_plan"]["editable_fields"]),
                         {"content.awards.0.amount", "content.awards.0.amount_text", "content.awards.0.rank"})

    def test_redundant_ancestor_and_leaf_selectors_are_rejected(self):
        source, target, regions = prize_edit()
        target["edit"] = {"editable": ["content.awards", "content.awards.0.amount"]}
        with self.assertRaisesRegex(ValueError, "Overlapping field"):
            self.compile_edit(source, target, regions)

    def test_locked_field_changes_are_rejected(self):
        source, target, regions = prize_edit()
        target["content"]["title"] = "個人獎"
        regions["content.title"] = [100, 100, 800, 200]
        with self.assertRaisesRegex(ValueError, "Changed locked"):
            self.compile_edit(source, target, regions)

    def test_numeric_and_display_amount_must_agree(self):
        source, target, regions = prize_edit()
        target["content"]["awards"][0]["amount_text"] = "$11,000"
        with self.assertRaisesRegex(ValueError, "Display amount"):
            self.compile_edit(source, target, regions)

    def test_amount_display_is_locked_unless_declared_dependent_or_editable(self):
        source, target, regions = prize_edit()
        target["edit"].pop("dependent")
        with self.assertRaisesRegex(ValueError, "Changed locked"):
            self.compile_edit(source, target, regions)

    def test_no_op_edit_is_rejected(self):
        source, target, regions = title_edit()
        target["content"] = copy.deepcopy(source["content"])
        with self.assertRaisesRegex(ValueError, "No-op"):
            self.compile_edit(source, target, regions)

    def test_structural_edits_need_a_new_layout(self):
        source, target, regions = title_edit()
        target["content"]["notice"] = "請準時集合"
        target["edit"]["editable"] = ["content"]
        regions["content.notice"] = [100, 400, 800, 600]
        with self.assertRaisesRegex(ValueError, "same field structure"):
            self.compile_edit(source, target, regions)

    def test_canvas_change_cannot_claim_bounded_edit(self):
        source, target, regions = title_edit()
        source["canvas"]["background"] = "#FBF6EA"
        target["canvas"]["background"] = "#FFFFFF"
        target["edit"]["editable"].append("canvas.background")
        regions["canvas.background"] = [0, 0, 100, 100]
        with self.assertRaisesRegex(ValueError, "Canvas changes"):
            self.compile_edit(source, target, regions)

    def test_reference_filename_is_bound_when_declared(self):
        source, target, regions = title_edit()
        target["edit"]["reference"] = "other.png"
        with self.assertRaisesRegex(ValueError, "filename"):
            self.compile_edit(source, target, regions)
        target["edit"]["reference"] = "source.png"
        model.validate_task(self.compile_edit(source, target, regions))

    def test_reference_dimensions_must_match_source_request(self):
        ref = dict(self.reference, size=[800, 450])
        with self.assertRaisesRegex(ValueError, "dimensions"):
            self.compile_edit(ref=ref)

    def test_regions_exactly_match_changed_fields(self):
        for regions in ({}, {"content.other": [100, 100, 800, 300]},
                        {"content.title": [100, 100, 800, 300], "content.other": [10, 10, 20, 20]}):
            with self.subTest(regions=regions), self.assertRaisesRegex(ValueError, "each changed leaf"):
                self.compile_edit(regions=regions)

    def test_unsafe_regions_are_rejected(self):
        for box in ([0, 0, 1600, 900], [-1, 0, 100, 100], [10, 10, 10, 100],
                    [0, 0, 1601, 900], [True, 0, 100, 100], [0.0, 0, 100, 100], [0, 0, 100]):
            with self.subTest(box=box), self.assertRaises(ValueError):
                self.compile_edit(regions={"content.title": box})

    def test_compiled_task_is_isolated_from_all_input_mutations(self):
        source, target, regions = title_edit()
        ref = copy.deepcopy(self.reference)
        task = self.compile_edit(source, target, regions, ref)
        before = copy.deepcopy(task)
        source["content"]["title"] = "來源變更"
        target["content"]["title"] = "目標變更"
        regions["content.title"][0] = 300
        ref["size"][0] = 800
        self.assertEqual(task, before)
        model.validate_task(task)

    def test_task_content_or_prompt_mutation_invalidates_snapshot(self):
        baseline = self.compile_edit()
        for field in ("request", "source_request", "prompt"):
            task = copy.deepcopy(baseline)
            if field == "prompt":
                task[field] += " create something else"
            else:
                task[field]["content"]["title"] = "變更"
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "snapshot|prompt"):
                model.validate_task(task)

    def test_rehashed_forged_edit_plan_is_still_rederived(self):
        task = self.compile_edit()
        task["edit_plan"]["locked_fields"] = []
        task["prompt"] = model.make_prompt(task)
        task["task_sha256"] = model.digest({k: v for k, v in task.items() if k != "task_sha256"})
        with self.assertRaisesRegex(ValueError, "Noncanonical task field"):
            model.validate_task(task)

    def test_engine_version_does_not_invalidate_compatible_wire_record(self):
        task = model.compile_task(request())
        task["engine_version"] = "historical-compatible-engine"
        task["task_sha256"] = model.digest({k: v for k, v in task.items() if k != "task_sha256"})
        model.validate_task(task)

    def test_prompt_contains_complete_current_task_without_previous_task_leak(self):
        earlier = model.compile_task(request("第一項活動"))
        later = model.compile_task(request("第二項活動"))
        self.assertIn("第二項活動", later["prompt"])
        self.assertNotIn("第一項活動", later["prompt"])
        self.assertNotEqual(earlier["task_id"], later["task_id"])
        self.assertIn(later["task_id"], later["prompt"])

    def test_strict_json_rejects_duplicate_keys_and_nonfinite_numbers(self):
        for text in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                model.loads(text)


if __name__ == "__main__":
    unittest.main()
