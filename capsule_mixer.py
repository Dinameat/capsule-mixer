"""Capsule Mixer: rule-based educational outfit suggester.

Reads a synthetic wardrobe CSV and recommends up to three explainable outfits
for a chosen occasion and weather condition using the Python standard library.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

REQUIRED_COLUMNS: tuple[str, ...] = (
    "item_id",
    "category",
    "color",
    "fabric",
    "season",
    "occasion",
    "warmth",
)
ALLOWED_CATEGORIES: frozenset[str] = frozenset(
    {"top", "bottom", "outerwear", "shoes", "accessory"}
)
ALLOWED_SEASONS: frozenset[str] = frozenset(
    {"spring", "summer", "autumn", "winter"}
)
ALLOWED_OCCASIONS: frozenset[str] = frozenset(
    {"office", "casual", "smart-casual"}
)

DEFAULT_DATA_PATH: Path = Path(__file__).resolve().parent / "data" / "wardrobe.csv"


class WardrobeValidationError(ValueError):
    """Raised when a wardrobe CSV violates one or more schema rules."""

    def __init__(self, errors: Sequence[str]) -> None:
        self.errors: list[str] = list(errors)
        message = "Wardrobe CSV validation failed:\n" + "\n".join(
            f"- {error}" for error in self.errors
        )
        super().__init__(message)


@dataclass(frozen=True)
class Item:
    """A single synthetic wardrobe item loaded from the CSV."""

    item_id: str
    category: str
    color: str
    fabric: str
    seasons: tuple[str, ...]
    occasions: tuple[str, ...]
    warmth: int

    def matches_occasion(self, occasion: str) -> bool:
        """Return True if this item fits the requested occasion."""
        return "all" in self.occasions or occasion in self.occasions

    def matches_season(self, requested_seasons: Sequence[str]) -> bool:
        """Return True if this item fits any of the requested seasons."""
        if "all" in self.seasons:
            return True
        return any(season in self.seasons for season in requested_seasons)

    def display_label(self) -> str:
        """Return a factual label built only from CSV columns."""
        return f"{self.color} {self.fabric} ({self.item_id})"


def _parse_tag_list(
    raw_value: str,
    allowed_values: frozenset[str],
    field_name: str,
    row_number: int,
) -> tuple[tuple[str, ...] | None, str | None]:
    """Validate a comma-separated tag field ('all' or allowed lowercase tags)."""
    if raw_value != raw_value.lower():
        return (
            None,
            f"Row {row_number}: '{field_name}' must be lowercase (got {raw_value!r}).",
        )
    if any(char.isspace() for char in raw_value):
        return (
            None,
            f"Row {row_number}: '{field_name}' must not contain spaces (got {raw_value!r}).",
        )
    if raw_value == "all":
        return ("all",), None

    parts = raw_value.split(",")
    if any(part == "" for part in parts):
        return (
            None,
            f"Row {row_number}: '{field_name}' has an empty value in {raw_value!r}.",
        )
    if "all" in parts:
        return (
            None,
            f"Row {row_number}: '{field_name}' cannot mix 'all' with specific values (got {raw_value!r}).",
        )

    invalid_values = [part for part in parts if part not in allowed_values]
    if invalid_values:
        allowed_text = ", ".join(sorted(allowed_values))
        bad_text = ", ".join(invalid_values)
        return (
            None,
            f"Row {row_number}: invalid '{field_name}' value(s) {bad_text!r}. Allowed: all or {allowed_text}.",
        )

    if len(set(parts)) != len(parts):
        return (
            None,
            f"Row {row_number}: '{field_name}' contains duplicate values in {raw_value!r}.",
        )

    return tuple(parts), None


def _parse_warmth(raw_value: str, row_number: int) -> tuple[int | None, str | None]:
    """Validate that warmth is an integer from 1 to 5 without surrounding spaces."""
    if raw_value.strip() != raw_value or not raw_value.isdigit():
        return (
            None,
            f"Row {row_number}: 'warmth' must be an integer from 1 to 5 (got {raw_value!r}).",
        )

    warmth = int(raw_value)
    if not 1 <= warmth <= 5:
        return (
            None,
            f"Row {row_number}: 'warmth' must be between 1 and 5 (got {warmth}).",
        )

    return warmth, None


def _validate_header(fieldnames: Sequence[str] | None) -> list[str]:
    """Validate that the CSV header matches REQUIRED_COLUMNS exactly."""
    if fieldnames is None:
        return ["Header row is missing; file is empty."]

    actual = tuple(fieldnames)
    if actual == REQUIRED_COLUMNS:
        return []

    errors: list[str] = []
    missing = [col for col in REQUIRED_COLUMNS if col not in actual]
    extra = [col for col in actual if col not in REQUIRED_COLUMNS]

    if missing:
        errors.append(f"Header missing required column(s): {', '.join(missing)}.")
    if extra:
        errors.append(f"Header has unexpected column(s): {', '.join(extra)}.")
    if not missing and not extra:
        errors.append(
            f"Header columns are in the wrong order. Expected: {', '.join(REQUIRED_COLUMNS)}."
        )
    return errors


def load_wardrobe(csv_path: Path | str) -> list[Item]:
    """Load and validate wardrobe items from a UTF-8 CSV file.

    Raises:
        FileNotFoundError: If csv_path does not exist.
        WardrobeValidationError: If any header or row validation rule fails.
    """
    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError(f"Wardrobe CSV not found: {path}")

    items: list[Item] = []
    errors: list[str] = []
    seen_ids: dict[str, int] = {}

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, restkey="__extra__", restval=None)
        header_errors = _validate_header(reader.fieldnames)
        if header_errors:
            raise WardrobeValidationError(header_errors)

        for row_number, raw_row in enumerate(reader, start=2):
            row_errors: list[str] = []

            if "__extra__" in raw_row:
                row_errors.append(
                    f"Row {row_number}: row has more values than header columns."
                )

            missing_fields = [
                col for col in REQUIRED_COLUMNS if raw_row.get(col) is None
            ]
            if missing_fields:
                row_errors.append(
                    f"Row {row_number}: missing value(s) for column(s): {', '.join(missing_fields)}."
                )
                errors.extend(row_errors)
                continue

            empty_fields = [
                col for col in REQUIRED_COLUMNS if raw_row[col].strip() == ""
            ]
            if empty_fields:
                row_errors.append(
                    f"Row {row_number}: empty cell(s) in column(s): {', '.join(empty_fields)}."
                )
                errors.extend(row_errors)
                continue

            item_id = raw_row["item_id"]
            if item_id != item_id.lower() or any(char.isspace() for char in item_id):
                row_errors.append(
                    f"Row {row_number}: 'item_id' must be lowercase with no spaces (got {item_id!r})."
                )
            elif item_id in seen_ids:
                first_row = seen_ids[item_id]
                row_errors.append(
                    f"Row {row_number}: duplicate 'item_id' {item_id!r} (first seen on row {first_row})."
                )
            else:
                seen_ids[item_id] = row_number

            category = raw_row["category"]
            if category not in ALLOWED_CATEGORIES:
                allowed_text = ", ".join(sorted(ALLOWED_CATEGORIES))
                row_errors.append(
                    f"Row {row_number}: invalid 'category' {category!r}. Allowed: {allowed_text}."
                )

            color = raw_row["color"]
            if (
                color != color.lower()
                or color.strip() != color
                or "," in color
                or color.startswith("#")
            ):
                row_errors.append(
                    f"Row {row_number}: 'color' must be a single lowercase color name (got {color!r})."
                )

            fabric = raw_row["fabric"]
            if fabric != fabric.lower() or fabric.strip() != fabric:
                row_errors.append(
                    f"Row {row_number}: 'fabric' must be lowercase without leading/trailing spaces (got {fabric!r})."
                )

            seasons, season_error = _parse_tag_list(
                raw_row["season"], ALLOWED_SEASONS, "season", row_number
            )
            if season_error:
                row_errors.append(season_error)

            occasions, occasion_error = _parse_tag_list(
                raw_row["occasion"], ALLOWED_OCCASIONS, "occasion", row_number
            )
            if occasion_error:
                row_errors.append(occasion_error)

            warmth, warmth_error = _parse_warmth(raw_row["warmth"], row_number)
            if warmth_error:
                row_errors.append(warmth_error)

            if row_errors:
                errors.extend(row_errors)
                continue

            assert seasons is not None
            assert occasions is not None
            assert warmth is not None

            items.append(
                Item(
                    item_id=item_id,
                    category=category,
                    color=color,
                    fabric=fabric,
                    seasons=seasons,
                    occasions=occasions,
                    warmth=warmth,
                )
            )

    if errors:
        raise WardrobeValidationError(errors)

    return items
