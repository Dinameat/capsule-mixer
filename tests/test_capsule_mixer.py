"""Unit tests for Capsule Mixer."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
