"""Unit tests for Capsule Mixer."""

from __future__ import annotations

from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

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
        self.assertEqual(items[0].warmth, 2)
        self.assertEqual(items[0].occasions, ("office", "smart-casual"))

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

    def test_unknown_weather_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            capsule_mixer.recommend_outfits(self.items, "office", "stormy")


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


if __name__ == "__main__":
    unittest.main()
