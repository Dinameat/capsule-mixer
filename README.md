# Capsule Mixer

A small, educational Python CLI project that suggests up to three explainable outfits from a **synthetic** wardrobe CSV for a chosen occasion and weather.

> **Status:** v1 rule-based baseline. Standard library only — no machine learning, no LLM, no external APIs, no web UI, and no real wardrobe data. This is an educational demo, not professional styling advice.

## Why this project

FitRisk explored fit and sizing data. Capsule Mixer takes the next step: turning wardrobe items into simple, transparent outfit suggestions. It is a small portfolio project for practising Python basics, CSV validation, deterministic rule engines, unit testing, and clear documentation.

## Requirements

- Python `3.11+` recommended (standard library only; no `pip` installs needed).
- Also compatible with Python `3.9+` via `from __future__ import annotations`.
- On macOS use `python3` (as in the commands below); there is often no `python` command.

## How to run

```bash
python3 capsule_mixer.py --occasion office --weather cool
```

Optional flags:

- `--data path/to/wardrobe.csv` — use a custom CSV (default: `data/wardrobe.csv` next to `capsule_mixer.py`).
- `--json` — print deterministic, indented JSON instead of plain text.

Valid inputs:

- `--occasion`: `office`, `casual`, `smart-casual`
- `--weather`: `hot`, `warm`, `mild`, `cool`, `cold`
- Season aliases also accepted for `--weather`: `spring` (`mild`), `summer` (`hot`), `autumn` (`cool`), `winter` (`cold`). When used, the CLI notes the mapping in the output header.

Exit codes:

- `0`: at least one valid outfit found and printed.
- `1`: valid CLI arguments and CSV, but no outfit could be built (with a clear explanation of the gap).
- `2`: invalid CLI argument, missing CSV file, or CSV schema/validation error (printed to `stderr`).

## Sample output

### `office` / `cool`

```text
$ python3 capsule_mixer.py --occasion office --weather cool
Occasion: office | Weather: cool (season: autumn; target warmth: 4/5)

Outfit 1 — score 10/10 (warmth 4/4, color 4/4, completeness 2/2)
- top: navy merino wool (top_02)
- bottom: navy wool (bottom_01)
- shoes: black leather (shoes_01)
- outerwear: camel wool (outer_01)
Why: Office pieces for cool weather: all-neutral palette, average warmth 4/5 vs target 4/5, includes matching outerwear.

Outfit 2 — score 10/10 (warmth 4/4, color 4/4, completeness 2/2)
- top: navy merino wool (top_02)
- bottom: navy wool (bottom_01)
- shoes: brown suede (shoes_03)
- outerwear: camel wool (outer_01)
Why: Office pieces for cool weather: all-neutral palette, average warmth 4.25/5 vs target 4/5, includes matching outerwear.

Outfit 3 — score 9/10 (warmth 4/4, color 3/4, completeness 2/2)
- top: white cotton (top_01)
- bottom: navy wool (bottom_01)
- shoes: black leather (shoes_01)
- outerwear: camel wool (outer_01)
Why: Office pieces for cool weather: all-neutral palette, average warmth 3.5/5 vs target 4/5, includes matching outerwear.
```

### `casual` / `summer` (season alias)

```text
$ python3 capsule_mixer.py --occasion casual --weather summer
Occasion: casual | Weather: hot (from season alias 'summer'; season: summer; target warmth: 1/5)

Outfit 1 — score 10/10 (warmth 4/4, color 4/4, completeness 2/2)
- top: beige linen (top_03)
- bottom: cream linen (bottom_04)
- shoes: white leather (shoes_02)
Why: Casual pieces for hot weather: all-neutral palette, average warmth 1.33/5 vs target 1/5, light core set.

Outfit 2 — score 10/10 (warmth 4/4, color 4/4, completeness 2/2)
- top: black ribbed cotton (top_04)
- bottom: cream linen (bottom_04)
- shoes: white leather (shoes_02)
Why: Casual pieces for hot weather: all-neutral palette, average warmth 1.33/5 vs target 1/5, light core set.

Outfit 3 — score 9/10 (warmth 3/4, color 4/4, completeness 2/2)
- top: beige linen (top_03)
- bottom: beige cotton twill (bottom_02)
- shoes: white leather (shoes_02)
Why: Casual pieces for hot weather: all-neutral palette, average warmth 2/5 vs target 1/5, light core set.
```

### `formal` / `summer` (invalid occasion)

```text
$ python3 capsule_mixer.py --occasion formal --weather summer
Error: invalid occasion 'formal'. Choose from: casual, office, smart-casual.
```

When the inputs are valid but the wardrobe cannot fill a request, the CLI explains the gap instead of inventing an item, for example:

```text
$ python3 capsule_mixer.py --occasion smart-casual --weather hot
Occasion: smart-casual | Weather: hot (season: summer; target warmth: 1/5)

Missing required category for 'smart-casual' in 'hot' weather (season: summer): bottom.
```

## Weather mapping

Defined directly in `capsule_mixer.py` so it is easy to read and edit:

| Weather | Matching season(s) | Target warmth (1–5) | Auto-outerwear? |
|---|---|---|---|
| `hot` | `summer` | `1` | no |
| `warm` | `spring`, `summer` | `2` | no |
| `mild` | `spring`, `autumn` | `3` | no |
| `cool` | `autumn` | `4` | yes (when matching piece exists) |
| `cold` | `winter` | `5` | yes (when matching piece exists) |

Season aliases: `spring` → `mild`, `summer` → `hot`, `autumn` → `cool`, `winter` → `cold`.

## Outfit rules and scoring

### Hard rules

- Every outfit requires exactly one `top`, one `bottom`, and one pair of `shoes`. `outerwear` and `accessory` are optional.
- Every item must match the requested occasion (`all` or includes the occasion) and at least one mapped season (`all` or includes a mapped season).
- No color may appear more than **2 times** in the same outfit.
- Never invent an item that is not in the CSV. If no valid outfit exists, explain whether the wardrobe is empty, no items match the occasion/season, a required category is missing, or every combination exceeds the color-repeat limit.
- For `cool` and `cold`, matching `outerwear` is added automatically when available. If none matches (or outerwear breaks the color limit), the outfit is returned with a note stating it is lighter than ideal.
- Results are deterministic: at most **3** distinct `(top, bottom, shoes)` core outfits, sorted by score then item IDs.

### 10-point score formula

| Component | Max points | How it is scored |
|---|---|---|
| Warmth match | `4` | `diff = abs(avg_warmth - target_warmth)`: `≤ 0.5` → `4`, `≤ 1.0` → `3`, `≤ 1.5` → `2`, `≤ 2.5` → `1`, else `0` |
| Color harmony | `4` | Neutrals (`white`, `black`, `navy`, `beige`, `cream`, `brown`, `camel`); any other color counts as an accent. `≤ 1` accent and `≤ 3` unique colors → `4`; `≤ 1` accent → `3`; `2` accents → `1`; `3+` accents → `0` |
| Completeness | `2` | Required core (`top` + `bottom` + `shoes`) → `1`; weather-appropriate layering (`outerwear` present for `cool`/`cold`, absent for `hot`/`warm`/`mild`) → `+1` |

These thresholds are simple baseline assumptions for learning and comparison, not universal styling rules.

## Synthetic dataset & validation

`data/wardrobe.csv` contains 15 synthetic items (`5` tops, `4` bottoms, `3` shoes, `2` outerwear, `1` accessory). See `data/data_dictionary.md` for full column rules.

The loader validates:

- Exactly these header columns, in any order (columns are read by name): `item_id,category,color,fabric,season,occasion,warmth`.
- Non-empty, unique, lowercase `item_id` with no spaces.
- Allowed lowercase `category` (`top`, `bottom`, `outerwear`, `shoes`, `accessory`).
- Single lowercase `color` name (no commas or `#` codes) and lowercase `fabric`.
- `season` and `occasion` are `all` or comma-separated allowed lowercase values with no spaces or duplicates.
- Integer `warmth` from `1` to `5`.
- No empty cells or extra/missing values. All errors (across rows, and across fields within a row) are collected with CSV row numbers and reported together.
- UTF-8 files are read as-is; a UTF-8 BOM is tolerated, and non-UTF-8 files are reported as a validation error.

Do not put real purchase history, body measurements, photos, or personal wardrobe details in the public repository.

## Project structure

```text
capsule-mixer/
├── README.md
├── .gitignore
├── capsule_mixer.py
├── data/
│   ├── data_dictionary.md
│   └── wardrobe.csv
└── tests/
    └── test_capsule_mixer.py
```

## Running tests

```bash
python3 -m unittest discover -s tests -v
```

The suite covers valid loading, every CSV validation error (including multi-row and multi-field error collection, BOM and column-order handling), empty wardrobe, missing occasion, missing category, the full occasion × weather request matrix, weather mapping and target warmth, color-repeat cap, season/occasion filtering, outerwear auto-add and fallback notes, determinism, JSON output, and CLI error handling.

## Limitations

- The wardrobe is synthetic and tiny (15 items).
- Labels show `color fabric (item_id)` rather than garment nouns like "shirt" or "loafers" because the CSV does not contain garment names.
- Rules and neutral-color groupings reflect simple assumptions, not expert styling advice.
- No user accounts, photos, shopping links, or real body data.
- No accuracy claims: this is an explainable, rule-based educational demo.

## فارسی — خلاصه

**Capsule Mixer** یک پروژهٔ کوچک آموزشی با پایتون (فقط با کتابخانهٔ استاندارد، بدون یادگیری ماشین یا API خارجی) است که از یک فایل CSV ساختگی از کمد لباس، برای یک موقعیت و آب‌وهوای مشخص تا **سه ست پیشنهادی** با دلیل و ریزامتیاز برمی‌گرداند.

- **اجرا:** `python3 capsule_mixer.py --occasion office --weather cool` (گزینه‌های اختیاری: `--data` برای مسیر فایل CSV و `--json` برای خروجی JSON).
- **اعتبارسنجی:** تمام قواعد `data_dictionary.md` بررسی می‌شوند و همهٔ خطاها همراه با شمارهٔ سطر گزارش می‌شوند.
- **قاعده‌محور و قابل‌توضیح:** هر ست شامل یک `top`، یک `bottom` و یک `shoes` است؛ در هوای `cool` و `cold` در صورت وجود، `outerwear` مناسب خودکار اضافه می‌شود، هیچ رنگی بیش از دو بار تکرار نمی‌شود و ست‌ها بر اساس امتیاز ۱۰نمره‌ای (گرمی، هماهنگی رنگ و کامل‌بودن) به‌صورت قطعی (deterministic) رتبه‌بندی می‌شوند.
- **نام‌های مستعار فصل:** برای راحتی، `spring`، `summer`، `autumn` و `winter` هم در `--weather` پذیرفته و به نزدیک‌ترین وضعیت آب‌وهوا نگاشت می‌شوند.
- **تست‌ها:** `python3 -m unittest discover -s tests -v`

داده‌ها کاملاً ساختگی هستند و این نسخه صرفاً یک نمونهٔ آموزشی قاعده‌محور است، نه مشاورهٔ حرفه‌ای استایل.
