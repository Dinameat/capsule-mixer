"""Unit tests for Capsule Mixer.
Author: Dina Torabi (https://github.com/Dinameat)
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import capsule_mixer

DEFAULT_HEADER = "item_id,category,color,fabric,season,occasion,warmth\n"
VALID_ROW = "top_01,top,white,cotton,all,\"office,smart-casual\",2\n"


def _write_temp_csv(directory: str, content: str) -> Path:
    path = Path(directory) / "wardrobe.csv"
    path.write_text(content, encoding="utf-8")
    return path


class LoadWardrobeTests(unittest.TestCase):
    """Tests for CSV loading and data-dictionary validation rules."""

    def test_loads_default_synthetic_wardrobe(self) -> None:
        items = capsule_mixer.load_wardrobe(capsule_mixer.DEFAULT_DATA_PATH)
        self.assertEqual(len(items), 15)
        self.assertEqual(items[0].item_id, "top_01")
        self.assertEqual(items[0].name, "white cotton shirt")
        self.assertEqual(items[0].display_label(), "white cotton shirt (top_01)")
        self.assertEqual(items[0].warmth, 2)
        self.assertEqual(items[0].occasions, ("office", "smart-casual"))

    def test_optional_name_blank_falls_back_to_color_and_fabric(self) -> None:
        content = (
            "item_id,name,category,color,fabric,season,occasion,warmth\n"
            "top_01,,top,white,cotton,all,office,2\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            items = capsule_mixer.load_wardrobe(path)
        self.assertIsNone(items[0].name)
        self.assertEqual(items[0].display_label(), "white cotton (top_01)")

    def test_uppercase_optional_name_raises_validation_error(self) -> None:
        content = (
            "item_id,name,category,color,fabric,season,occasion,warmth\n"
            "top_01,White Shirt,top,white,cotton,all,office,2\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                capsule_mixer.load_wardrobe(path)
        self.assertIn("name", str(ctx.exception))

    def test_header_only_csv_loads_empty_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, DEFAULT_HEADER)
            self.assertEqual(capsule_mixer.load_wardrobe(path), [])

    def test_missing_column_raises_validation_error(self) -> None:
        content = (
            "item_id,category,color,fabric,season,occasion\n"
            "top_01,top,white,cotton,all,office\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                capsule_mixer.load_wardrobe(path)
        self.assertIn("warmth", str(ctx.exception))

    def test_duplicate_id_raises_validation_error(self) -> None:
        content = (
            DEFAULT_HEADER
            + VALID_ROW
            + "top_01,bottom,navy,wool,autumn,office,4\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                capsule_mixer.load_wardrobe(path)
        self.assertIn("duplicate", str(ctx.exception).lower())
        self.assertIn("Row 3", str(ctx.exception))

    def test_bad_category_raises_validation_error(self) -> None:
        content = DEFAULT_HEADER + "top_01,shirt,white,cotton,all,office,2\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                capsule_mixer.load_wardrobe(path)
        self.assertIn("category", str(ctx.exception))
        self.assertIn("Row 2", str(ctx.exception))

    def test_bad_season_values_raise_validation_error(self) -> None:
        bad_rows = [
            "top_01,top,white,cotton,\"all,summer\",office,2\n",
            "top_01,top,white,cotton,\"spring, summer\",office,2\n",
            "top_01,top,white,cotton,monsoon,office,2\n",
        ]
        for row in bad_rows:
            with self.subTest(row=row.strip()):
                with tempfile.TemporaryDirectory() as tmp:
                    path = _write_temp_csv(tmp, DEFAULT_HEADER + row)
                    with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                        capsule_mixer.load_wardrobe(path)
                self.assertIn("season", str(ctx.exception))

    def test_bad_occasion_values_raise_validation_error(self) -> None:
        bad_rows = [
            "top_01,top,white,cotton,all,\"all,office\",2\n",
            "top_01,top,white,cotton,all,\"office, casual\",2\n",
            "top_01,top,white,cotton,all,wedding,2\n",
        ]
        for row in bad_rows:
            with self.subTest(row=row.strip()):
                with tempfile.TemporaryDirectory() as tmp:
                    path = _write_temp_csv(tmp, DEFAULT_HEADER + row)
                    with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                        capsule_mixer.load_wardrobe(path)
                self.assertIn("occasion", str(ctx.exception))

    def test_invalid_warmth_raises_validation_error(self) -> None:
        bad_values = ["0", "6", "two", "2.5", "-1"]
        for value in bad_values:
            with self.subTest(warmth=value):
                content = (
                    DEFAULT_HEADER
                    + f"top_01,top,white,cotton,all,office,{value}\n"
                )
                with tempfile.TemporaryDirectory() as tmp:
                    path = _write_temp_csv(tmp, content)
                    with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                        capsule_mixer.load_wardrobe(path)
                self.assertIn("warmth", str(ctx.exception))

    def test_empty_cell_raises_validation_error(self) -> None:
        content = DEFAULT_HEADER + "top_01,top,,cotton,all,office,2\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                capsule_mixer.load_wardrobe(path)
        self.assertIn("empty cell", str(ctx.exception).lower())
        self.assertIn("color", str(ctx.exception))

    def test_collects_multiple_row_errors_at_once(self) -> None:
        content = (
            DEFAULT_HEADER
            + "top_01,shirt,white,cotton,all,office,9\n"
            + "top_01,top,,cotton,monsoon,wedding,2\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                capsule_mixer.load_wardrobe(path)
        message = str(ctx.exception)
        self.assertIn("Row 2", message)
        self.assertIn("Row 3", message)
        self.assertGreaterEqual(len(ctx.exception.errors), 3)

    def test_row_with_empty_cell_still_reports_other_errors(self) -> None:
        content = DEFAULT_HEADER + "top_01,shirt,,cotton,monsoon,wedding,two\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                capsule_mixer.load_wardrobe(path)
        errors = ctx.exception.errors
        self.assertTrue(any("empty cell" in error for error in errors))
        self.assertTrue(any("category" in error for error in errors))
        self.assertTrue(any("season" in error for error in errors))
        self.assertTrue(any("occasion" in error for error in errors))
        self.assertTrue(any("warmth" in error for error in errors))
        self.assertTrue(all(error.startswith("Row 2:") for error in errors))

    def test_warmth_with_spaces_or_non_ascii_digits_is_rejected(self) -> None:
        for value in [" 2", "2 ", "²"]:
            with self.subTest(warmth=value):
                content = (
                    DEFAULT_HEADER
                    + f"top_01,top,white,cotton,all,office,{value}\n"
                )
                with tempfile.TemporaryDirectory() as tmp:
                    path = _write_temp_csv(tmp, content)
                    with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                        capsule_mixer.load_wardrobe(path)
                self.assertIn("warmth", str(ctx.exception))

    def test_header_columns_may_be_in_any_order(self) -> None:
        content = (
            "category,item_id,color,fabric,season,occasion,warmth\n"
            "top,top_01,white,cotton,all,office,2\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            items = capsule_mixer.load_wardrobe(path)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].item_id, "top_01")
        self.assertEqual(items[0].category, "top")
        self.assertEqual(items[0].warmth, 2)

    def test_extra_or_duplicate_header_columns_are_rejected(self) -> None:
        bad_headers = [
            DEFAULT_HEADER.rstrip("\n") + ",notes\n",
            "item_id,item_id,category,color,fabric,season,occasion,warmth\n",
        ]
        for header in bad_headers:
            with self.subTest(header=header.strip()):
                content = header + "top_01,top_01,top,white,cotton,all,office,2\n"
                with tempfile.TemporaryDirectory() as tmp:
                    path = _write_temp_csv(tmp, content)
                    with self.assertRaises(capsule_mixer.WardrobeValidationError) as ctx:
                        capsule_mixer.load_wardrobe(path)
                message = str(ctx.exception)
                self.assertTrue(
                    "unexpected" in message or "duplicate" in message, message
                )

    def test_utf8_bom_is_accepted(self) -> None:
        content = "\ufeff" + DEFAULT_HEADER + VALID_ROW
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            items = capsule_mixer.load_wardrobe(path)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].item_id, "top_01")


class RecommendOutfitsTests(unittest.TestCase):
    """Tests for outfit matching, scoring, diagnostics, and determinism."""

    def setUp(self) -> None:
        self.items = capsule_mixer.load_wardrobe(capsule_mixer.DEFAULT_DATA_PATH)

    def test_empty_wardrobe_returns_helpful_message(self) -> None:
        result = capsule_mixer.recommend_outfits([], "office", "cool")
        self.assertEqual(result.outfits, ())
        self.assertIsNotNone(result.message)
        self.assertIn("no items", result.message.lower())

    def test_missing_occasion_returns_helpful_message(self) -> None:
        result = capsule_mixer.recommend_outfits(self.items, "formal", "summer")
        self.assertEqual(result.outfits, ())
        self.assertIsNotNone(result.message)
        self.assertIn("formal", result.message.lower())

    def test_missing_category_reports_which_category_is_missing(self) -> None:
        tops_and_shoes = [
            item for item in self.items if item.category in {"top", "shoes"}
        ]
        result = capsule_mixer.recommend_outfits(tops_and_shoes, "office", "cool")
        self.assertEqual(result.outfits, ())
        self.assertIsNotNone(result.message)
        self.assertIn("bottom", result.message.lower())

    def test_color_rule_prevents_repeating_same_color_more_than_twice(self) -> None:
        all_black = [
            capsule_mixer.Item("top_01", "top", "black", "cotton", ("all",), ("all",), 2),
            capsule_mixer.Item("bottom_01", "bottom", "black", "wool", ("all",), ("all",), 3),
            capsule_mixer.Item("shoes_01", "shoes", "black", "leather", ("all",), ("all",), 3),
        ]
        result = capsule_mixer.recommend_outfits(all_black, "office", "mild")
        self.assertEqual(result.outfits, ())
        self.assertIn("color", (result.message or "").lower())

    def test_office_cool_returns_three_complete_matching_outfits_with_outerwear(self) -> None:
        result = capsule_mixer.recommend_outfits(self.items, "office", "cool")
        self.assertEqual(len(result.outfits), 3)
        self.assertEqual(result.seasons, ("autumn",))
        for outfit in result.outfits:
            categories = {item.category for item in outfit.items}
            self.assertTrue({"top", "bottom", "shoes", "outerwear"}.issubset(categories))
            color_counts = Counter(item.color for item in outfit.items)
            self.assertLessEqual(max(color_counts.values()), 2)
            for item in outfit.items:
                self.assertTrue(item.matches_occasion("office"))
                self.assertTrue(item.matches_season(("autumn",)))

    def test_casual_summer_excludes_non_matching_items(self) -> None:
        result = capsule_mixer.recommend_outfits(self.items, "casual", "summer")
        self.assertEqual(len(result.outfits), 3)
        for outfit in result.outfits:
            ids = {item.item_id for item in outfit.items}
            self.assertNotIn("shoes_01", ids)
            self.assertNotIn("bottom_01", ids)
            categories = {item.category for item in outfit.items}
            self.assertTrue({"top", "bottom", "shoes"}.issubset(categories))
            for item in outfit.items:
                self.assertTrue(item.matches_occasion("casual"))
                self.assertTrue(item.matches_season(("summer",)))

    def test_cool_without_outerwear_adds_lighter_than_ideal_note(self) -> None:
        no_outerwear = [item for item in self.items if item.category != "outerwear"]
        result = capsule_mixer.recommend_outfits(no_outerwear, "office", "cool")
        self.assertGreater(len(result.outfits), 0)
        for outfit in result.outfits:
            self.assertTrue(
                any("lighter than ideal" in note.lower() for note in outfit.notes)
            )

    def test_results_are_deterministic_and_at_most_three(self) -> None:
        first = capsule_mixer.recommend_outfits(self.items, "office", "cool")
        second = capsule_mixer.recommend_outfits(self.items, "office", "cool")
        self.assertEqual(first, second)
        self.assertLessEqual(len(first.outfits), 3)

    def test_rain_penalizes_suede_and_prefers_leather_in_office_cool(self) -> None:
        result = capsule_mixer.recommend_outfits(
            self.items, "office", "cool", rain=True
        )
        self.assertGreater(len(result.outfits), 0)
        first_ids = {item.item_id for item in result.outfits[0].items}
        self.assertIn("shoes_01", first_ids)
        self.assertNotIn("shoes_03", first_ids)
        self.assertGreater(result.outfits[0].score.rain_points, 0)

    def test_rain_boosts_technical_shell_in_casual_mild(self) -> None:
        result = capsule_mixer.recommend_outfits(
            self.items, "casual", "mild", rain=True
        )
        self.assertGreater(len(result.outfits), 0)
        first_ids = {item.item_id for item in result.outfits[0].items}
        self.assertIn("outer_02", first_ids)
        self.assertIn("rain-friendly", result.outfits[0].reason.lower())

    def test_diverse_reduces_item_reuse_across_top_three(self) -> None:
        plain = capsule_mixer.recommend_outfits(self.items, "casual", "mild")
        diverse = capsule_mixer.recommend_outfits(
            self.items, "casual", "mild", diverse=True
        )
        self.assertEqual(len(diverse.outfits), 3)
        plain_unique = {item.item_id for o in plain.outfits for item in o.items}
        diverse_unique = {item.item_id for o in diverse.outfits for item in o.items}
        self.assertGreaterEqual(len(diverse_unique), len(plain_unique))
        # Deterministic too
        self.assertEqual(
            diverse,
            capsule_mixer.recommend_outfits(
                self.items, "casual", "mild", diverse=True
            ),
        )

    def test_unknown_weather_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            capsule_mixer.recommend_outfits(self.items, "office", "stormy")

    def test_weather_mapping_matches_the_specification(self) -> None:
        self.assertEqual(capsule_mixer.WEATHER_TO_SEASONS["hot"], ("summer",))
        self.assertEqual(capsule_mixer.WEATHER_TO_SEASONS["warm"], ("spring", "summer"))
        self.assertEqual(capsule_mixer.WEATHER_TO_SEASONS["mild"], ("spring", "autumn"))
        self.assertEqual(capsule_mixer.WEATHER_TO_SEASONS["cool"], ("autumn",))
        self.assertEqual(capsule_mixer.WEATHER_TO_SEASONS["cold"], ("winter",))
        self.assertEqual(
            capsule_mixer.WEATHER_TO_TARGET_WARMTH,
            {"hot": 1, "warm": 2, "mild": 3, "cool": 4, "cold": 5},
        )

    def test_every_valid_request_returns_consistent_outfits_or_an_explained_gap(self) -> None:
        # The synthetic wardrobe has no smart-casual bottom for spring/summer,
        # so these two requests must return an explicit missing-category message.
        expected_gaps = {("smart-casual", "hot"), ("smart-casual", "warm")}
        for occasion in sorted(capsule_mixer.ALLOWED_OCCASIONS):
            for weather in capsule_mixer.WEATHER_TO_SEASONS:
                with self.subTest(occasion=occasion, weather=weather):
                    result = capsule_mixer.recommend_outfits(self.items, occasion, weather)
                    self.assertEqual(result, capsule_mixer.recommend_outfits(self.items, occasion, weather))
                    self.assertEqual(result.seasons, capsule_mixer.WEATHER_TO_SEASONS[weather])
                    self.assertEqual(result.target_warmth, capsule_mixer.WEATHER_TO_TARGET_WARMTH[weather])

                    if (occasion, weather) in expected_gaps:
                        self.assertEqual(result.outfits, ())
                        self.assertIn("bottom", (result.message or "").lower())
                        continue

                    self.assertGreaterEqual(len(result.outfits), 1)
                    self.assertLessEqual(len(result.outfits), 3)

                    cores = set()
                    for outfit in result.outfits:
                        categories = [item.category for item in outfit.items]
                        self.assertEqual(categories.count("top"), 1)
                        self.assertEqual(categories.count("bottom"), 1)
                        self.assertEqual(categories.count("shoes"), 1)
                        self.assertLessEqual(categories.count("outerwear"), 1)
                        self.assertLessEqual(categories.count("accessory"), 1)
                        color_counts = Counter(item.color for item in outfit.items)
                        self.assertLessEqual(max(color_counts.values()), 2)
                        for item in outfit.items:
                            self.assertTrue(item.matches_occasion(occasion))
                            self.assertTrue(item.matches_season(result.seasons))
                        core = tuple(
                            item.item_id
                            for item in outfit.items
                            if item.category in {"top", "bottom", "shoes"}
                        )
                        cores.add(core)
                    self.assertEqual(len(cores), len(result.outfits))

    def test_cold_weather_adds_outerwear_when_available(self) -> None:
        result = capsule_mixer.recommend_outfits(self.items, "office", "cold")
        self.assertEqual(result.seasons, ("winter",))
        self.assertEqual(result.target_warmth, 5)
        self.assertEqual(len(result.outfits), 3)
        for outfit in result.outfits:
            categories = {item.category for item in outfit.items}
            self.assertIn("outerwear", categories)
            for item in outfit.items:
                self.assertTrue(item.matches_season(("winter",)))

    def test_cold_without_matching_outerwear_explains_lighter_outfit(self) -> None:
        result = capsule_mixer.recommend_outfits(self.items, "smart-casual", "cold")
        self.assertGreaterEqual(len(result.outfits), 1)
        for outfit in result.outfits:
            self.assertNotIn("outerwear", {item.category for item in outfit.items})
            self.assertTrue(
                any("lighter than ideal" in note.lower() for note in outfit.notes)
            )

    def test_warm_and_mild_accept_either_mapped_season(self) -> None:
        warm = capsule_mixer.recommend_outfits(self.items, "office", "warm")
        self.assertEqual(warm.seasons, ("spring", "summer"))
        self.assertEqual(warm.target_warmth, 2)
        for outfit in warm.outfits:
            for item in outfit.items:
                self.assertTrue(
                    item.matches_season(("spring", "summer")),
                    f"{item.item_id} does not match spring or summer",
                )

        mild = capsule_mixer.recommend_outfits(self.items, "casual", "mild")
        self.assertEqual(mild.seasons, ("spring", "autumn"))
        self.assertEqual(mild.target_warmth, 3)
        for outfit in mild.outfits:
            for item in outfit.items:
                self.assertTrue(item.matches_season(("spring", "autumn")))


class CliTests(unittest.TestCase):
    """Tests for CLI arguments, formatting, exit codes, and error messages."""

    def _run_cli(self, *args: str) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = capsule_mixer.main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_cli_office_cool_succeeds_with_three_outfits(self) -> None:
        code, stdout, stderr = self._run_cli("--occasion", "office", "--weather", "cool")
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertIn("Outfit 1", stdout)
        self.assertIn("Outfit 2", stdout)
        self.assertIn("Outfit 3", stdout)
        self.assertIn("Why:", stdout)

    def test_cli_casual_summer_succeeds_using_season_alias(self) -> None:
        code, stdout, stderr = self._run_cli(
            "--occasion", "casual", "--weather", "summer"
        )
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertIn("from season alias 'summer'", stdout)
        self.assertIn("Outfit 1", stdout)

    def test_cli_rejects_invalid_occasion(self) -> None:
        code, stdout, stderr = self._run_cli(
            "--occasion", "formal", "--weather", "summer"
        )
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn("invalid occasion 'formal'", stderr.lower())
        self.assertIn("office", stderr)

    def test_cli_rejects_invalid_weather(self) -> None:
        code, stdout, stderr = self._run_cli(
            "--occasion", "office", "--weather", "stormy"
        )
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn("invalid weather 'stormy'", stderr.lower())
        self.assertIn("cool", stderr)

    def test_cli_json_output_is_valid_and_complete(self) -> None:
        code, stdout, stderr = self._run_cli(
            "--occasion", "office", "--weather", "cool", "--json"
        )
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        payload = json.loads(stdout)
        self.assertEqual(payload["occasion"], "office")
        self.assertEqual(payload["weather"], "cool")
        self.assertEqual(len(payload["outfits"]), 3)
        self.assertIn("score", payload["outfits"][0])

    def test_cli_empty_wardrobe_returns_exit_code_1_with_message(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, DEFAULT_HEADER)
            code, stdout, stderr = self._run_cli(
                "--occasion", "office", "--weather", "cool", "--data", str(path)
            )
        self.assertEqual(code, 1)
        self.assertEqual(stderr, "")
        self.assertIn("no items", stdout.lower())

    def test_cli_missing_data_file_returns_exit_code_2(self) -> None:
        code, stdout, stderr = self._run_cli(
            "--occasion",
            "office",
            "--weather",
            "cool",
            "--data",
            "does_not_exist.csv",
        )
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn("not found", stderr.lower())

    def test_cli_reports_csv_validation_errors_with_row_numbers(self) -> None:
        content = (
            DEFAULT_HEADER
            + "top_01,shirt,white,cotton,all,office,9\n"
            + "top_02,top,,cotton,monsoon,office,2\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_temp_csv(tmp, content)
            code, stdout, stderr = self._run_cli(
                "--occasion", "office", "--weather", "cool", "--data", str(path)
            )
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn("Row 2", stderr)
        self.assertIn("Row 3", stderr)
        self.assertIn("category", stderr)
        self.assertIn("empty cell", stderr.lower())


class CapsulePackerTests(unittest.TestCase):
    """Tests for multi-day capsule packing (CLI, JSON, and interactive prompt)."""

    def setUp(self) -> None:
        self.items = capsule_mixer.load_wardrobe(capsule_mixer.DEFAULT_DATA_PATH)

    def _run_cli(self, *args: str) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = capsule_mixer.main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_parse_plan_spec_valid_with_rain_and_dry(self) -> None:
        days = capsule_mixer.parse_plan_spec(
            "office:cool, casual:mild:rain, smart-casual:cool:dry",
            default_rain=False,
        )
        self.assertEqual(len(days), 3)
        self.assertEqual(
            (days[0].occasion, days[0].weather, days[0].rain),
            ("office", "cool", False),
        )
        self.assertEqual(
            (days[1].occasion, days[1].weather, days[1].rain),
            ("casual", "mild", True),
        )
        self.assertEqual(
            (days[2].occasion, days[2].weather, days[2].rain),
            ("smart-casual", "cool", False),
        )

    def test_parse_plan_spec_rejects_bad_entries(self) -> None:
        for bad_spec in ["", "office", "formal:cool", "office:stormy", "office:cool:snow"]:
            with self.subTest(spec=bad_spec):
                with self.assertRaises(ValueError):
                    capsule_mixer.parse_plan_spec(bad_spec)

    def test_pack_capsule_reuses_items_deterministically(self) -> None:
        days = capsule_mixer.parse_plan_spec(
            "office:cool,smart-casual:cool,casual:mild:rain"
        )
        plan_a = capsule_mixer.pack_capsule(self.items, days)
        plan_b = capsule_mixer.pack_capsule(self.items, days)
        self.assertEqual(plan_a, plan_b)
        self.assertEqual(len(plan_a.days), 3)
        self.assertLessEqual(len(plan_a.packed_items), 8)
        self.assertEqual([d.request.day_number for d in plan_a.days], [1, 2, 3])

    def test_pack_capsule_reports_impossible_day(self) -> None:
        no_shoes = [item for item in self.items if item.category != "shoes"]
        days = capsule_mixer.parse_plan_spec("office:cool")
        plan = capsule_mixer.pack_capsule(no_shoes, days)
        self.assertEqual(plan.days, ())
        self.assertIn("day 1", (plan.message or "").lower())
        self.assertIn("shoes", (plan.message or "").lower())

    def test_cli_plan_text_and_json_work(self) -> None:
        code, stdout, stderr = self._run_cli(
            "--plan", "office:cool,smart-casual:cool,casual:mild:rain"
        )
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertIn("Packing list:", stdout)
        self.assertIn("Day 1", stdout)
        self.assertIn("Day 3", stdout)

        jcode, jout, jerr = self._run_cli(
            "--plan", "office:cool,casual:mild:rain", "--json"
        )
        self.assertEqual(jcode, 0)
        self.assertEqual(jerr, "")
        payload = json.loads(jout)
        self.assertEqual(len(payload["days"]), 2)
        self.assertEqual(payload["total_items"], len(payload["packed_items"]))

    def test_cli_rejects_conflicting_or_missing_mode_flags(self) -> None:
        code_both, _, err_both = self._run_cli(
            "--plan", "office:cool", "--pack-days", "2"
        )
        self.assertEqual(code_both, 2)
        self.assertIn("not both", err_both.lower())

        code_none, _, err_none = self._run_cli()
        self.assertEqual(code_none, 2)
        self.assertIn("--occasion", err_none)

    def test_prompt_for_days_reads_interactive_answers(self) -> None:
        answers = iter(["office", "cool", "n", "casual", "mild", "y"])
        with redirect_stdout(io.StringIO()):
            with mock.patch("builtins.input", side_effect=lambda _prompt: next(answers)):
                days = capsule_mixer.prompt_for_days(2)
        self.assertEqual(len(days), 2)
        self.assertEqual(
            (days[0].occasion, days[0].weather, days[0].rain),
            ("office", "cool", False),
        )
        self.assertEqual(
            (days[1].occasion, days[1].weather, days[1].rain),
            ("casual", "mild", True),
        )


if __name__ == "__main__":
    unittest.main()
