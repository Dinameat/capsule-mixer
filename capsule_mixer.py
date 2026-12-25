"""Capsule Mixer: rule-based educational outfit suggester.
Author: Dina Torabi (https://github.com/Dinameat)
Copyright (c) 2026 Dina Torabi. Licensed under GPL-3.0-or-later (see LICENSE).

Reads a synthetic wardrobe CSV and recommends up to three explainable outfits
for a chosen occasion and weather condition using the Python standard library.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS: tuple[str, ...] = (
    "item_id",
    "category",
    "color",
    "fabric",
    "season",
    "occasion",
    "warmth",
)
OPTIONAL_COLUMNS: tuple[str, ...] = ("name",)
REQUIRED_CATEGORIES: tuple[str, ...] = ("top", "bottom", "shoes")
ALLOWED_CATEGORIES: frozenset[str] = frozenset(
    {"top", "bottom", "outerwear", "shoes", "accessory"}
)
ALLOWED_SEASONS: frozenset[str] = frozenset(
    {"spring", "summer", "autumn", "winter"}
)
ALLOWED_OCCASIONS: frozenset[str] = frozenset(
    {"office", "casual", "smart-casual"}
)

WEATHER_TO_SEASONS: dict[str, tuple[str, ...]] = {
    "hot": ("summer",),
    "warm": ("spring", "summer"),
    "mild": ("spring", "autumn"),
    "cool": ("autumn",),
    "cold": ("winter",),
}
WEATHER_TO_TARGET_WARMTH: dict[str, int] = {
    "hot": 1,
    "warm": 2,
    "mild": 3,
    "cool": 4,
    "cold": 5,
}
# Documented convenience aliases so season queries from data_dictionary.md
# (such as --weather summer) resolve cleanly to the nearest weather preset.
SEASON_WEATHER_ALIASES: dict[str, str] = {
    "spring": "mild",
    "summer": "hot",
    "autumn": "cool",
    "winter": "cold",
}
OUTERWEAR_WEATHER: frozenset[str] = frozenset({"cool", "cold"})

# Simple, editable baseline assumption used only for palette scoring.
NEUTRAL_COLORS: frozenset[str] = frozenset(
    {"white", "black", "navy", "beige", "cream", "brown", "camel"}
)
# Simple fabric rules used only when --rain is enabled.
RAIN_SENSITIVE_FABRICS: frozenset[str] = frozenset({"suede", "linen", "silk"})
RAIN_PROTECTIVE_FABRICS: frozenset[str] = frozenset({"technical fabric"})
RAIN_TOLERANT_SHOE_FABRICS: frozenset[str] = frozenset({"leather"})
MAX_SAME_COLOR: int = 2
MAX_OUTFITS: int = 3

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
    name: str | None = None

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
        if self.name:
            return f"{self.name} ({self.item_id})"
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
    if (
        raw_value.strip() != raw_value
        or not raw_value.isascii()
        or not raw_value.isdigit()
    ):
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
    """Validate required columns plus optional allowed columns.

    Column order is not enforced; columns are read by name.
    """
    if fieldnames is None:
        return ["Header row is missing; file is empty."]

    actual = list(fieldnames)
    allowed = set(REQUIRED_COLUMNS) | set(OPTIONAL_COLUMNS)
    errors: list[str] = []
    missing = [col for col in REQUIRED_COLUMNS if col not in actual]
    extra = [col for col in actual if col not in allowed]
    duplicates = sorted({col for col in actual if actual.count(col) > 1})

    if missing:
        errors.append(f"Header missing required column(s): {', '.join(missing)}.")
    if extra:
        errors.append(f"Header has unexpected column(s): {', '.join(extra)}.")
    if duplicates:
        errors.append(f"Header has duplicate column(s): {', '.join(duplicates)}.")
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

    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise WardrobeValidationError(
            [f"File is not valid UTF-8 text: {path} ({exc.reason})."]
        ) from exc

    with io.StringIO(text, newline="") as handle:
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

            empty_fields = [
                col
                for col in REQUIRED_COLUMNS
                if raw_row.get(col) is not None and raw_row[col].strip() == ""
            ]
            if empty_fields:
                row_errors.append(
                    f"Row {row_number}: empty cell(s) in column(s): {', '.join(empty_fields)}."
                )

            def has_value(column: str, row: dict[str, Any] = raw_row) -> bool:
                """True when the cell exists and is not empty, so it can be validated."""
                value = row.get(column)
                return value is not None and value.strip() != ""

            item_id = raw_row.get("item_id") or ""
            if has_value("item_id"):
                if item_id != item_id.lower() or any(
                    char.isspace() for char in item_id
                ):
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

            category = raw_row.get("category") or ""
            if has_value("category") and category not in ALLOWED_CATEGORIES:
                allowed_text = ", ".join(sorted(ALLOWED_CATEGORIES))
                row_errors.append(
                    f"Row {row_number}: invalid 'category' {category!r}. Allowed: {allowed_text}."
                )

            color = raw_row.get("color") or ""
            if has_value("color") and (
                color != color.lower()
                or color.strip() != color
                or "," in color
                or color.startswith("#")
            ):
                row_errors.append(
                    f"Row {row_number}: 'color' must be a single lowercase color name (got {color!r})."
                )

            fabric = raw_row.get("fabric") or ""
            if has_value("fabric") and (
                fabric != fabric.lower() or fabric.strip() != fabric
            ):
                row_errors.append(
                    f"Row {row_number}: 'fabric' must be lowercase without leading/trailing spaces (got {fabric!r})."
                )

            seasons: tuple[str, ...] | None = None
            if has_value("season"):
                seasons, season_error = _parse_tag_list(
                    raw_row["season"], ALLOWED_SEASONS, "season", row_number
                )
                if season_error:
                    row_errors.append(season_error)

            occasions: tuple[str, ...] | None = None
            if has_value("occasion"):
                occasions, occasion_error = _parse_tag_list(
                    raw_row["occasion"], ALLOWED_OCCASIONS, "occasion", row_number
                )
                if occasion_error:
                    row_errors.append(occasion_error)

            warmth: int | None = None
            if has_value("warmth"):
                warmth, warmth_error = _parse_warmth(raw_row["warmth"], row_number)
                if warmth_error:
                    row_errors.append(warmth_error)

            name: str | None = None
            raw_name = raw_row.get("name")
            if raw_name is not None and raw_name != "":
                if raw_name != raw_name.lower() or raw_name.strip() != raw_name:
                    row_errors.append(
                        f"Row {row_number}: optional 'name' must be lowercase "
                        f"without leading/trailing spaces (got {raw_name!r})."
                    )
                else:
                    name = raw_name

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
                    name=name,
                )
            )

    if errors:
        raise WardrobeValidationError(errors)

    return items


@dataclass(frozen=True)
class ScoreBreakdown:
    """Transparent score breakdown for a candidate outfit.

    Base score is out of 10 (warmth 0-4, color 0-4, completeness 0-2).
    When --rain is enabled, rain_points adds transparent fabric adjustments.
    """

    warmth_points: int
    color_points: int
    completeness_points: int
    avg_warmth: float
    target_warmth: int
    accent_colors: tuple[str, ...]
    unique_color_count: int
    rain_points: int = 0

    @property
    def total(self) -> int:
        """Total score (10-point base plus any rain fabric adjustment)."""
        return (
            self.warmth_points
            + self.color_points
            + self.completeness_points
            + self.rain_points
        )


@dataclass(frozen=True)
class Outfit:
    """A single recommended outfit with its score breakdown and explanation."""

    items: tuple[Item, ...]
    score: ScoreBreakdown
    reason: str
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class RecommendationResult:
    """Result returned by the outfit engine for a single request."""

    occasion: str
    weather: str
    seasons: tuple[str, ...]
    target_warmth: int
    outfits: tuple[Outfit, ...]
    message: str | None = None
    requested_weather: str | None = None
    rain: bool = False


@dataclass(frozen=True)
class DayRequest:
    """A single day's requirements for the multi-day capsule packer."""

    day_number: int
    occasion: str
    weather: str
    rain: bool = False


@dataclass(frozen=True)
class PackedDay:
    """Assigned outfit for one day inside a multi-day capsule plan."""

    request: DayRequest
    resolved_weather: str
    seasons: tuple[str, ...]
    outfit: Outfit


@dataclass(frozen=True)
class CapsulePlan:
    """Minimal-item capsule wardrobe plan covering multiple requested days."""

    days: tuple[PackedDay, ...]
    packed_items: tuple[Item, ...]
    message: str | None = None


def resolve_weather(raw_weather: str) -> str:
    """Normalize a weather keyword or documented season alias."""
    if raw_weather in WEATHER_TO_SEASONS:
        return raw_weather
    if raw_weather in SEASON_WEATHER_ALIASES:
        return SEASON_WEATHER_ALIASES[raw_weather]
    allowed = ", ".join(WEATHER_TO_SEASONS)
    aliases = ", ".join(SEASON_WEATHER_ALIASES)
    raise ValueError(
        f"Invalid weather {raw_weather!r}. "
        f"Choose from: {allowed} (season aliases: {aliases})."
    )


def has_valid_color_counts(
    items: Sequence[Item],
    max_same_color: int = MAX_SAME_COLOR,
) -> bool:
    """Return True if no color appears more than max_same_color times."""
    counts = Counter(item.color for item in items)
    return all(count <= max_same_color for count in counts.values())


def score_outfit(
    items: Sequence[Item],
    weather: str,
    rain: bool = False,
) -> ScoreBreakdown:
    """Score an outfit using visible, editable baseline rules.

    Base points breakdown (max 10):
    - Warmth match (0-4): closeness of average item warmth to target warmth.
    - Color harmony (0-4): prefers neutrals plus at most one accent color.
    - Completeness (0-2): required core (1) + weather-appropriate layering (1).

    Optional rain adjustment (when rain=True):
    - -2 per item in RAIN_SENSITIVE_FABRICS (suede, linen, silk).
    - +2 for outerwear in RAIN_PROTECTIVE_FABRICS (technical fabric).
    - +1 for shoes in RAIN_TOLERANT_SHOE_FABRICS (leather).
    """
    target_warmth = WEATHER_TO_TARGET_WARMTH[weather]
    avg_warmth = sum(item.warmth for item in items) / len(items)
    warmth_diff = abs(avg_warmth - target_warmth)

    if warmth_diff <= 0.5:
        warmth_points = 4
    elif warmth_diff <= 1.0:
        warmth_points = 3
    elif warmth_diff <= 1.5:
        warmth_points = 2
    elif warmth_diff <= 2.5:
        warmth_points = 1
    else:
        warmth_points = 0

    unique_colors = sorted({item.color for item in items})
    accent_colors = tuple(
        color for color in unique_colors if color not in NEUTRAL_COLORS
    )
    if len(accent_colors) <= 1 and len(unique_colors) <= 3:
        color_points = 4
    elif len(accent_colors) <= 1:
        color_points = 3
    elif len(accent_colors) == 2:
        color_points = 1
    else:
        color_points = 0

    categories = {item.category for item in items}
    has_core = all(category in categories for category in REQUIRED_CATEGORIES)
    has_outerwear = "outerwear" in categories
    has_rain_shell = any(
        item.category == "outerwear" and item.fabric in RAIN_PROTECTIVE_FABRICS
        for item in items
    )
    needs_outerwear = weather in OUTERWEAR_WEATHER

    completeness_points = 1 if has_core else 0
    if (
        (needs_outerwear and has_outerwear)
        or (not needs_outerwear and not has_outerwear)
        or (rain and has_rain_shell)
    ):
        completeness_points += 1

    rain_points = 0
    if rain:
        for item in items:
            if item.fabric in RAIN_SENSITIVE_FABRICS:
                rain_points -= 2
            if item.category == "outerwear" and item.fabric in RAIN_PROTECTIVE_FABRICS:
                rain_points += 2
            if item.category == "shoes" and item.fabric in RAIN_TOLERANT_SHOE_FABRICS:
                rain_points += 1

    return ScoreBreakdown(
        warmth_points=warmth_points,
        color_points=color_points,
        completeness_points=completeness_points,
        avg_warmth=round(avg_warmth, 2),
        target_warmth=target_warmth,
        accent_colors=accent_colors,
        unique_color_count=len(unique_colors),
        rain_points=rain_points,
    )


def build_reason(
    items: Sequence[Item],
    occasion: str,
    weather: str,
    score: ScoreBreakdown,
    rain: bool = False,
) -> str:
    """Build a short, plain-language explanation for a suggested outfit."""
    categories = {item.category for item in items}
    if len(score.accent_colors) == 0:
        palette_text = "all-neutral palette"
    elif len(score.accent_colors) == 1:
        palette_text = f"neutral palette with one accent ({score.accent_colors[0]})"
    else:
        palette_text = f"mixed palette ({len(score.accent_colors)} accents)"

    warmth_text = (
        f"average warmth {score.avg_warmth:g}/5 vs target {score.target_warmth}/5"
    )
    if weather in OUTERWEAR_WEATHER and "outerwear" in categories:
        layer_text = "includes matching outerwear"
    elif weather in OUTERWEAR_WEATHER:
        layer_text = "lighter than ideal (no matching outerwear)"
    elif rain and any(
        item.category == "outerwear" and item.fabric in RAIN_PROTECTIVE_FABRICS
        for item in items
    ):
        layer_text = "adds rain-friendly outerwear"
    elif "accessory" in categories:
        layer_text = "includes an optional accessory"
    else:
        layer_text = "light core set"

    reason = (
        f"{occasion.capitalize()} pieces for {weather} weather: "
        f"{palette_text}, {warmth_text}, {layer_text}."
    )
    if rain:
        sensitive = [
            f"{item.fabric} ({item.item_id})"
            for item in items
            if item.fabric in RAIN_SENSITIVE_FABRICS
        ]
        if sensitive:
            reason += f" Rain caution: {', '.join(sensitive)}."
        else:
            reason += " Rain-friendly fabrics."
    return reason


def _rank_key(outfit: Outfit) -> tuple[int, int, int, int, tuple[str, ...]]:
    """Deterministic sort key: highest score first, then item IDs."""
    return (
        -outfit.score.total,
        -outfit.score.warmth_points,
        -outfit.score.color_points,
        -outfit.score.completeness_points,
        tuple(item.item_id for item in outfit.items),
    )


def _select_diverse_outfits(
    ranked_candidates: Sequence[Outfit],
    max_outfits: int,
) -> tuple[Outfit, ...]:
    """Greedily pick outfits that balance score with low item overlap."""
    if not ranked_candidates or max_outfits <= 0:
        return ()

    remaining = list(ranked_candidates)
    selected: list[Outfit] = [remaining.pop(0)]
    used_ids: set[str] = {item.item_id for item in selected[0].items}

    while remaining and len(selected) < max_outfits:
        def diversity_key(
            outfit: Outfit,
            seen_ids: set[str] = used_ids,
        ) -> tuple[int, int, int, int, int, int, tuple[str, ...]]:
            reused = sum(1 for item in outfit.items if item.item_id in seen_ids)
            adjusted_score = outfit.score.total - reused
            return (-adjusted_score, reused, *_rank_key(outfit))

        remaining.sort(key=diversity_key)
        chosen = remaining.pop(0)
        selected.append(chosen)
        used_ids.update(item.item_id for item in chosen.items)

    return tuple(selected)


def _evaluate_candidates(
    items: Sequence[Item],
    occasion: str,
    weather: str,
    *,
    requested_weather: str,
    rain: bool = False,
) -> tuple[list[Outfit], str | None]:
    """Return sorted best outfit per (top, bottom, shoes) core or a gap message."""
    seasons = WEATHER_TO_SEASONS[weather]
    seasons_text = "/".join(seasons)

    if not items:
        return (
            [],
            "No items in the wardrobe CSV. Add synthetic items before requesting outfits.",
        )

    occasion_matches = [item for item in items if item.matches_occasion(occasion)]
    if not occasion_matches:
        return (
            [],
            (
                f"No items match the '{occasion}' occasion. "
                f"Add items tagged with '{occasion}' or 'all'."
            ),
        )

    matching_items = [
        item for item in occasion_matches if item.matches_season(seasons)
    ]
    if not matching_items:
        return (
            [],
            (
                f"No items match both the '{occasion}' occasion and "
                f"'{weather}' weather (season: {seasons_text})."
            ),
        )

    by_category: dict[str, list[Item]] = {
        category: [] for category in ALLOWED_CATEGORIES
    }
    for item in matching_items:
        by_category[item.category].append(item)

    for category_items in by_category.values():
        category_items.sort(key=lambda item: item.item_id)

    missing_categories = [
        category for category in REQUIRED_CATEGORIES if not by_category[category]
    ]
    if missing_categories:
        missing_text = ", ".join(missing_categories)
        return (
            [],
            (
                f"Missing required category for '{occasion}' in '{weather}' "
                f"weather (season: {seasons_text}): {missing_text}."
            ),
        )

    tops = by_category["top"]
    bottoms = by_category["bottom"]
    shoes_list = by_category["shoes"]
    outerwear_list = by_category["outerwear"]
    accessory_list = by_category["accessory"]
    needs_outerwear = weather in OUTERWEAR_WEATHER
    rain_shells = [
        outer for outer in outerwear_list if outer.fabric in RAIN_PROTECTIVE_FABRICS
    ]

    best_per_core: list[Outfit] = []
    for top, bottom, shoes in product(tops, bottoms, shoes_list):
        if needs_outerwear and outerwear_list:
            outer_choices: list[Item | None] = list(outerwear_list)
        elif rain and rain_shells:
            outer_choices = [None, *rain_shells]
        else:
            outer_choices = [None]

        accessory_choices: list[Item | None] = [None, *accessory_list]
        candidates_for_core: list[Outfit] = []

        for outer, accessory in product(outer_choices, accessory_choices):
            chosen = [top, bottom, shoes]
            notes: list[str] = []
            if outer is not None:
                chosen.append(outer)
            elif needs_outerwear:
                notes.append(
                    "Lighter than ideal: no matching outerwear found for this request."
                )
            if accessory is not None:
                chosen.append(accessory)

            if not has_valid_color_counts(chosen):
                continue

            score = score_outfit(chosen, weather, rain=rain)
            reason = build_reason(chosen, occasion, weather, score, rain=rain)
            candidates_for_core.append(
                Outfit(
                    items=tuple(chosen),
                    score=score,
                    reason=reason,
                    notes=tuple(notes),
                )
            )

        # If cool/cold outerwear broke the color rule for this core, try without it.
        if not candidates_for_core and needs_outerwear and outerwear_list:
            for accessory in accessory_choices:
                chosen = [top, bottom, shoes]
                if accessory is not None:
                    chosen.append(accessory)
                if not has_valid_color_counts(chosen):
                    continue
                score = score_outfit(chosen, weather, rain=rain)
                reason = build_reason(chosen, occasion, weather, score, rain=rain)
                candidates_for_core.append(
                    Outfit(
                        items=tuple(chosen),
                        score=score,
                        reason=reason,
                        notes=(
                            "Lighter than ideal: matching outerwear exceeded the color-repeat limit.",
                        ),
                    )
                )

        if candidates_for_core:
            candidates_for_core.sort(key=_rank_key)
            best_per_core.append(candidates_for_core[0])

    if not best_per_core:
        return (
            [],
            (
                f"Matching top, bottom, and shoes exist for '{occasion}' in "
                f"'{weather}' weather, but every combination repeats a color "
                f"more than {MAX_SAME_COLOR} times."
            ),
        )

    best_per_core.sort(key=_rank_key)
    return best_per_core, None


def recommend_outfits(
    items: Sequence[Item],
    occasion: str,
    weather: str,
    max_outfits: int = MAX_OUTFITS,
    *,
    rain: bool = False,
    diverse: bool = False,
) -> RecommendationResult:
    """Recommend up to max_outfits distinct outfits for occasion and weather."""
    requested_weather = weather
    weather = resolve_weather(weather)
    seasons = WEATHER_TO_SEASONS[weather]
    target_warmth = WEATHER_TO_TARGET_WARMTH[weather]

    candidates, message = _evaluate_candidates(
        items,
        occasion,
        weather,
        requested_weather=requested_weather,
        rain=rain,
    )
    if not candidates:
        return RecommendationResult(
            occasion=occasion,
            weather=weather,
            seasons=seasons,
            target_warmth=target_warmth,
            outfits=(),
            message=message,
            requested_weather=requested_weather,
            rain=rain,
        )

    if diverse:
        selected = _select_diverse_outfits(candidates, max_outfits)
    else:
        selected = tuple(candidates[:max_outfits])

    return RecommendationResult(
        occasion=occasion,
        weather=weather,
        seasons=seasons,
        target_warmth=target_warmth,
        outfits=selected,
        requested_weather=requested_weather,
        rain=rain,
    )


def parse_plan_spec(plan_spec: str, *, default_rain: bool = False) -> list[DayRequest]:
    """Parse a comma-separated capsule plan string like 'office:cool,casual:mild:rain'."""
    entries = [entry.strip() for entry in plan_spec.split(",") if entry.strip()]
    if not entries:
        raise ValueError(
            "Plan is empty. Use comma-separated entries like 'office:cool,casual:mild:rain'."
        )

    days: list[DayRequest] = []
    allowed_occasions = ", ".join(sorted(ALLOWED_OCCASIONS))
    for day_number, entry in enumerate(entries, start=1):
        parts = [part.strip().lower() for part in entry.split(":")]
        if len(parts) not in (2, 3):
            raise ValueError(
                f"Day {day_number} ({entry!r}): use 'occasion:weather' "
                "or 'occasion:weather:rain'."
            )

        occasion, raw_weather = parts[0], parts[1]
        if occasion not in ALLOWED_OCCASIONS:
            raise ValueError(
                f"Day {day_number}: invalid occasion {occasion!r}. "
                f"Choose from: {allowed_occasions}."
            )
        resolve_weather(raw_weather)

        rain = default_rain
        if len(parts) == 3:
            flag = parts[2]
            if flag == "rain":
                rain = True
            elif flag == "dry":
                rain = False
            else:
                raise ValueError(
                    f"Day {day_number}: invalid rain flag {flag!r}. Use 'rain' or 'dry'."
                )

        days.append(
            DayRequest(
                day_number=day_number,
                occasion=occasion,
                weather=raw_weather,
                rain=rain,
            )
        )
    return days


def prompt_for_days(day_count: int) -> list[DayRequest]:
    """Interactively prompt for each day's occasion, weather, and rain flag."""
    if not 1 <= day_count <= 14:
        raise ValueError("Please choose between 1 and 14 days for interactive packing.")

    occasions_text = ", ".join(sorted(ALLOWED_OCCASIONS))
    weather_text = ", ".join(WEATHER_TO_SEASONS)
    days: list[DayRequest] = []

    for day_number in range(1, day_count + 1):
        print(f"\nDay {day_number} of {day_count}")
        while True:
            occasion = input(f"  Occasion ({occasions_text}): ").strip().lower()
            if occasion in ALLOWED_OCCASIONS:
                break
            print(f"  Please choose from: {occasions_text}.")

        while True:
            raw_weather = input(
                f"  Weather ({weather_text}; season aliases allowed): "
            ).strip().lower()
            try:
                resolve_weather(raw_weather)
                break
            except ValueError as exc:
                print(f"  {exc}")

        while True:
            rain_answer = input("  Expect rain? (y/n) [n]: ").strip().lower()
            if rain_answer in ("", "n", "no"):
                rain = False
                break
            if rain_answer in ("y", "yes"):
                rain = True
                break
            print("  Please answer 'y' or 'n'.")

        days.append(
            DayRequest(
                day_number=day_number,
                occasion=occasion,
                weather=raw_weather,
                rain=rain,
            )
        )

    return days


def pack_capsule(
    items: Sequence[Item],
    days: Sequence[DayRequest],
) -> CapsulePlan:
    """Select a minimal set of wardrobe items that covers all requested days.

    Uses a deterministic greedy pass: most constrained days are assigned first,
    preferring candidates that reuse already-packed items while breaking ties by
    outfit score and item IDs.
    """
    if not days:
        return CapsulePlan(
            days=(),
            packed_items=(),
            message="No days provided for capsule packing.",
        )

    evaluated: list[tuple[DayRequest, str, tuple[str, ...], list[Outfit]]] = []
    for day in days:
        resolved_weather = resolve_weather(day.weather)
        seasons = WEATHER_TO_SEASONS[resolved_weather]
        candidates, message = _evaluate_candidates(
            items,
            day.occasion,
            resolved_weather,
            requested_weather=day.weather,
            rain=day.rain,
        )
        if not candidates:
            return CapsulePlan(
                days=(),
                packed_items=(),
                message=f"Day {day.day_number} ({day.occasion}/{day.weather}): {message}",
            )
        evaluated.append((day, resolved_weather, seasons, candidates))

    # Anchor on days with the fewest valid options first for smaller capsules.
    evaluated.sort(key=lambda entry: (len(entry[3]), entry[0].day_number))

    packed_ids: set[str] = set()
    packed_map: dict[str, Item] = {}
    chosen_days: list[PackedDay] = []

    for day, resolved_weather, seasons, candidates in evaluated:
        def pack_key(
            outfit: Outfit,
            already_packed: set[str] = packed_ids,
        ) -> tuple[int, int, int, int, int, tuple[str, ...]]:
            new_items = sum(
                1 for item in outfit.items if item.item_id not in already_packed
            )
            return (new_items, *_rank_key(outfit))

        best_outfit = min(candidates, key=pack_key)
        for item in best_outfit.items:
            packed_ids.add(item.item_id)
            packed_map[item.item_id] = item
        chosen_days.append(
            PackedDay(
                request=day,
                resolved_weather=resolved_weather,
                seasons=seasons,
                outfit=best_outfit,
            )
        )

    chosen_days.sort(key=lambda packed: packed.request.day_number)
    category_order = {
        "top": 0,
        "bottom": 1,
        "outerwear": 2,
        "shoes": 3,
        "accessory": 4,
    }
    packed_items = tuple(
        sorted(
            packed_map.values(),
            key=lambda item: (category_order.get(item.category, 99), item.item_id),
        )
    )
    return CapsulePlan(days=tuple(chosen_days), packed_items=packed_items)


def _outfit_to_dict(outfit: Outfit) -> dict[str, Any]:
    """Serialize an Outfit dataclass into a JSON-ready dictionary."""
    return {
        "items": [
            {
                "item_id": item.item_id,
                "name": item.name,
                "category": item.category,
                "color": item.color,
                "fabric": item.fabric,
                "seasons": list(item.seasons),
                "occasions": list(item.occasions),
                "warmth": item.warmth,
            }
            for item in outfit.items
        ],
        "score": {
            "total": outfit.score.total,
            "warmth_points": outfit.score.warmth_points,
            "color_points": outfit.score.color_points,
            "completeness_points": outfit.score.completeness_points,
            "rain_points": outfit.score.rain_points,
            "avg_warmth": outfit.score.avg_warmth,
            "target_warmth": outfit.score.target_warmth,
            "accent_colors": list(outfit.score.accent_colors),
            "unique_color_count": outfit.score.unique_color_count,
        },
        "reason": outfit.reason,
        "notes": list(outfit.notes),
    }


def format_capsule_text(plan: CapsulePlan) -> str:
    """Format a multi-day capsule plan as clean, readable CLI text."""
    if not plan.days:
        return plan.message or "No capsule plan could be built."

    usage_days: dict[str, list[int]] = {item.item_id: [] for item in plan.packed_items}
    for packed_day in plan.days:
        for item in packed_day.outfit.items:
            usage_days[item.item_id].append(packed_day.request.day_number)

    lines = [
        f"Capsule plan for {len(plan.days)} day(s) — {len(plan.packed_items)} total item(s) packed",
        "",
        "Packing list:",
    ]
    for item in plan.packed_items:
        days_text = ", ".join(str(day_num) for day_num in usage_days[item.item_id])
        lines.append(f"- {item.category}: {item.display_label()} [day(s): {days_text}]")

    for packed_day in plan.days:
        req = packed_day.request
        score = packed_day.outfit.score
        weather_text = packed_day.resolved_weather
        if req.weather != packed_day.resolved_weather:
            weather_text = f"{packed_day.resolved_weather} (alias '{req.weather}')"
        rain_suffix = "; rain: yes" if req.rain else ""
        score_label = f"{score.total}/10" if not req.rain else f"{score.total}"
        lines.append("")
        lines.append(
            f"Day {req.day_number} — {req.occasion} | {weather_text}{rain_suffix} — score {score_label}"
        )
        for item in packed_day.outfit.items:
            lines.append(f"- {item.category}: {item.display_label()}")
        lines.append(f"Why: {packed_day.outfit.reason}")
        for note in packed_day.outfit.notes:
            lines.append(f"Note: {note}")

    return "\n".join(lines)


def format_capsule_json(plan: CapsulePlan) -> str:
    """Format a multi-day capsule plan as deterministic, indented JSON."""
    payload: dict[str, Any] = {
        "total_items": len(plan.packed_items),
        "message": plan.message,
        "packed_items": [
            {
                "item_id": item.item_id,
                "name": item.name,
                "category": item.category,
                "color": item.color,
                "fabric": item.fabric,
                "warmth": item.warmth,
            }
            for item in plan.packed_items
        ],
        "days": [
            {
                "day_number": packed_day.request.day_number,
                "occasion": packed_day.request.occasion,
                "weather": packed_day.resolved_weather,
                "requested_weather": packed_day.request.weather,
                "rain": packed_day.request.rain,
                "seasons": list(packed_day.seasons),
                "outfit": _outfit_to_dict(packed_day.outfit),
            }
            for packed_day in plan.days
        ],
    }
    return json.dumps(payload, indent=2)


def format_result_text(result: RecommendationResult) -> str:
    """Format recommendations as clean, readable CLI text."""
    seasons_text = "/".join(result.seasons)
    detail_parts: list[str] = []
    if (
        result.requested_weather is not None
        and result.requested_weather != result.weather
    ):
        detail_parts.append(f"from season alias '{result.requested_weather}'")
    detail_parts.append(f"season: {seasons_text}")
    detail_parts.append(f"target warmth: {result.target_warmth}/5")
    if result.rain:
        detail_parts.append("rain: yes")
    details = "; ".join(detail_parts)

    lines = [
        f"Occasion: {result.occasion} | Weather: {result.weather} ({details})"
    ]

    if not result.outfits:
        lines.append("")
        lines.append(result.message or "No valid outfit could be built.")
        return "\n".join(lines)

    for index, outfit in enumerate(result.outfits, start=1):
        score = outfit.score
        breakdown_parts = [
            f"warmth {score.warmth_points}/4",
            f"color {score.color_points}/4",
            f"completeness {score.completeness_points}/2",
        ]
        if result.rain:
            breakdown_parts.append(f"rain {score.rain_points:+d}")
        score_label = f"{score.total}/10" if not result.rain else f"{score.total}"
        lines.append("")
        lines.append(
            f"Outfit {index} — score {score_label} ({', '.join(breakdown_parts)})"
        )
        for item in outfit.items:
            lines.append(f"- {item.category}: {item.display_label()}")
        lines.append(f"Why: {outfit.reason}")
        for note in outfit.notes:
            lines.append(f"Note: {note}")

    return "\n".join(lines)


def format_result_json(result: RecommendationResult) -> str:
    """Format recommendations as deterministic, indented JSON."""
    payload: dict[str, Any] = {
        "occasion": result.occasion,
        "weather": result.weather,
        "requested_weather": result.requested_weather or result.weather,
        "rain": result.rain,
        "seasons": list(result.seasons),
        "target_warmth": result.target_warmth,
        "message": result.message,
        "outfits": [_outfit_to_dict(outfit) for outfit in result.outfits],
    }
    return json.dumps(payload, indent=2)


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the Capsule Mixer CLI."""
    parser = argparse.ArgumentParser(
        prog="capsule_mixer.py",
        description=(
            "Suggest up to three rule-based outfits from a synthetic wardrobe CSV, "
            "or pack a minimal multi-day capsule. "
            "Educational demo only — not professional styling advice."
        ),
    )
    parser.add_argument(
        "--occasion",
        help="Target occasion: office, casual, or smart-casual.",
    )
    parser.add_argument(
        "--weather",
        help=(
            "Target weather: hot, warm, mild, cool, or cold "
            "(season aliases also accepted: spring, summer, autumn, winter)."
        ),
    )
    parser.add_argument(
        "--plan",
        help=(
            "Non-interactive multi-day capsule plan, e.g. "
            "'office:cool,casual:mild:rain,smart-casual:cool'."
        ),
    )
    parser.add_argument(
        "--pack-days",
        type=int,
        help="Interactively prompt for N days (1-14) and pack a minimal capsule.",
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA_PATH,
        help=f"Path to wardrobe CSV (default: {DEFAULT_DATA_PATH.name} in data/).",
    )
    parser.add_argument(
        "--rain",
        action="store_true",
        help="Penalize rain-sensitive fabrics (suede, linen, silk) and boost technical shells.",
    )
    parser.add_argument(
        "--diverse",
        action="store_true",
        help="Favor variety across the top 3 outfits instead of reusing the same pieces.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON instead of plain text.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point. Returns 0 on success, non-zero on invalid input or no match."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.plan is not None and args.pack_days is not None:
        print(
            "Error: use either --plan or --pack-days, not both.",
            file=sys.stderr,
        )
        return 2

    if args.plan is not None or args.pack_days is not None:
        try:
            items = load_wardrobe(args.data)
        except (FileNotFoundError, WardrobeValidationError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

        try:
            if args.plan is not None:
                days = parse_plan_spec(args.plan, default_rain=args.rain)
            else:
                days = prompt_for_days(args.pack_days)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

        plan = pack_capsule(items, days)
        if args.json:
            print(format_capsule_json(plan))
        else:
            print(format_capsule_text(plan))
        return 0 if plan.days else 1

    if not args.occasion or not args.weather:
        print(
            "Error: provide --occasion and --weather (or use --plan / --pack-days).",
            file=sys.stderr,
        )
        return 2

    occasion = args.occasion.strip().lower()
    raw_weather = args.weather.strip().lower()

    if occasion not in ALLOWED_OCCASIONS:
        allowed_occasions = ", ".join(sorted(ALLOWED_OCCASIONS))
        print(
            f"Error: invalid occasion {occasion!r}. "
            f"Choose from: {allowed_occasions}.",
            file=sys.stderr,
        )
        return 2

    try:
        resolve_weather(raw_weather)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    try:
        items = load_wardrobe(args.data)
    except (FileNotFoundError, WardrobeValidationError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    result = recommend_outfits(
        items,
        occasion=occasion,
        weather=raw_weather,
        rain=args.rain,
        diverse=args.diverse,
    )
    if args.json:
        print(format_result_json(result))
    else:
        print(format_result_text(result))

    return 0 if result.outfits else 1


if __name__ == "__main__":
    raise SystemExit(main())
