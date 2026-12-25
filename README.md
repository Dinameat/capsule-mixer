# Capsule Mixer

**Created by Dina Torabi** — GitHub: [@Dinameat](https://github.com/Dinameat)

> **Attribution:** This project was designed and built by Dina Torabi. If you reuse or adapt the code, please keep this credit and link back to [@Dinameat/capsule-mixer](https://github.com/Dinameat/capsule-mixer). Released under the [GNU GPL v3.0 or later](LICENSE): modified versions must stay open source under the same license and keep the author's name.

A small, educational Python CLI project that suggests up to three explainable outfits — or packs a minimal multi-day capsule — from a **synthetic** wardrobe CSV.

> **Status:** ✅ Completed — v0.2 rule-based baseline (final). Standard library only — no machine learning, no LLM, no external APIs, no web UI, and no real wardrobe data. This is an educational demo, not professional styling advice.

## Why this project

FitRisk explored fit and sizing data. Capsule Mixer takes the next step: turning wardrobe items into simple, transparent outfit suggestions. It is a small portfolio project for practising Python basics, CSV validation, deterministic rule engines, unit testing, CI, and clear documentation.

## Requirements

- Python `3.11+` recommended (standard library only; zero runtime dependencies).
- Also compatible with Python `3.9+` via `from __future__ import annotations`.

## How to run

### Single-day suggestions

```bash
python3 capsule_mixer.py --occasion office --weather cool
python3 capsule_mixer.py --occasion casual --weather mild --rain
python3 capsule_mixer.py --occasion office --weather cool --diverse
```

### Multi-day capsule packer

Non-interactive plan (`occasion:weather` or `occasion:weather:rain` / `:dry`):

```bash
python3 capsule_mixer.py --plan "office:cool,smart-casual:cool,casual:mild:rain"
```

Interactive prompt for `N` days (`1`–`14`):

```bash
python3 capsule_mixer.py --pack-days 3
```

### Common flags

- `--data path/to/wardrobe.csv` — use a custom CSV (default: `data/wardrobe.csv` next to `capsule_mixer.py`).
- `--rain` — apply rain fabric adjustments (penalizes `suede`, `linen`, `silk`; boosts `technical fabric` outerwear and `leather` shoes). With `--plan`, sets rain as the default for days without an explicit `:dry` or `:rain` tag.
- `--diverse` — greedily favor variety across the top 3 single-day outfits by penalizing reused item IDs.
- `--json` — print deterministic, indented JSON instead of plain text (works in single-day and capsule-packer modes).

### Valid inputs & exit codes

- `--occasion`: `office`, `casual`, `smart-casual`
- `--weather`: `hot`, `warm`, `mild`, `cool`, `cold` (season aliases accepted: `spring`→`mild`, `summer`→`hot`, `autumn`→`cool`, `winter`→`cold`)
- Exit codes:
  - `0`: valid outfits or capsule plan found and printed.
  - `1`: valid CLI arguments and CSV, but no outfit/plan could be built (explains the gap).
  - `2`: invalid CLI argument, conflicting mode flags, missing CSV file, or CSV schema/validation error (`stderr`).

## Sample outputs

### `office` / `cool`

```text
$ python3 capsule_mixer.py --occasion office --weather cool
Occasion: office | Weather: cool (season: autumn; target warmth: 4/5)

Outfit 1 — score 10/10 (warmth 4/4, color 4/4, completeness 2/2)
- top: navy merino wool sweater (top_02)
- bottom: navy wool trousers (bottom_01)
- shoes: black leather loafers (shoes_01)
- outerwear: camel wool coat (outer_01)
Why: Office pieces for cool weather: all-neutral palette, average warmth 4/5 vs target 4/5, includes matching outerwear.

Outfit 2 — score 10/10 (warmth 4/4, color 4/4, completeness 2/2)
- top: navy merino wool sweater (top_02)
- bottom: navy wool trousers (bottom_01)
- shoes: brown suede derby shoes (shoes_03)
- outerwear: camel wool coat (outer_01)
Why: Office pieces for cool weather: all-neutral palette, average warmth 4.25/5 vs target 4/5, includes matching outerwear.

Outfit 3 — score 9/10 (warmth 4/4, color 3/4, completeness 2/2)
- top: white cotton shirt (top_01)
- bottom: navy wool trousers (bottom_01)
- shoes: black leather loafers (shoes_01)
- outerwear: camel wool coat (outer_01)
Why: Office pieces for cool weather: all-neutral palette, average warmth 3.5/5 vs target 4/5, includes matching outerwear.
```

### `casual` / `mild` with `--rain`

```text
$ python3 capsule_mixer.py --occasion casual --weather mild --rain
Occasion: casual | Weather: mild (season: spring/autumn; target warmth: 3/5; rain: yes)

Outfit 1 — score 13 (warmth 4/4, color 4/4, completeness 2/2, rain +3)
- top: navy merino wool sweater (top_02)
- bottom: beige cotton twill chinos (bottom_02)
- shoes: white leather sneakers (shoes_02)
- outerwear: navy technical shell jacket (outer_02)
Why: Casual pieces for mild weather: all-neutral palette, average warmth 3/5 vs target 3/5, adds rain-friendly outerwear. Rain-friendly fabrics.

Outfit 2 — score 13 (warmth 4/4, color 4/4, completeness 2/2, rain +3)
- top: navy merino wool sweater (top_02)
- bottom: blue denim jeans (bottom_03)
- shoes: white leather sneakers (shoes_02)
- outerwear: navy technical shell jacket (outer_02)
Why: Casual pieces for mild weather: neutral palette with one accent (blue), average warmth 3/5 vs target 3/5, adds rain-friendly outerwear. Rain-friendly fabrics.

Outfit 3 — score 12 (warmth 4/4, color 3/4, completeness 2/2, rain +3)
- top: olive cotton tee (top_05)
- bottom: beige cotton twill chinos (bottom_02)
- shoes: white leather sneakers (shoes_02)
- outerwear: navy technical shell jacket (outer_02)
Why: Casual pieces for mild weather: neutral palette with one accent (olive), average warmth 2.5/5 vs target 3/5, adds rain-friendly outerwear. Rain-friendly fabrics.
```

### `office` / `cool` with `--diverse`

```text
$ python3 capsule_mixer.py --occasion office --weather cool --diverse
Occasion: office | Weather: cool (season: autumn; target warmth: 4/5)

Outfit 1 — score 10/10 (warmth 4/4, color 4/4, completeness 2/2)
- top: navy merino wool sweater (top_02)
- bottom: navy wool trousers (bottom_01)
- shoes: black leather loafers (shoes_01)
- outerwear: camel wool coat (outer_01)
Why: Office pieces for cool weather: all-neutral palette, average warmth 4/5 vs target 4/5, includes matching outerwear.

Outfit 2 — score 9/10 (warmth 4/4, color 3/4, completeness 2/2)
- top: white cotton shirt (top_01)
- bottom: beige cotton twill chinos (bottom_02)
- shoes: brown suede derby shoes (shoes_03)
- outerwear: camel wool coat (outer_01)
Why: Office pieces for cool weather: all-neutral palette, average warmth 3.5/5 vs target 4/5, includes matching outerwear.

Outfit 3 — score 10/10 (warmth 4/4, color 4/4, completeness 2/2)
- top: navy merino wool sweater (top_02)
- bottom: navy wool trousers (bottom_01)
- shoes: brown suede derby shoes (shoes_03)
- outerwear: camel wool coat (outer_01)
Why: Office pieces for cool weather: all-neutral palette, average warmth 4.25/5 vs target 4/5, includes matching outerwear.
```

### Multi-day capsule packer (`--plan`)

```text
$ python3 capsule_mixer.py --plan "office:cool,smart-casual:cool,casual:mild:rain"
Capsule plan for 3 day(s) — 7 total item(s) packed

Packing list:
- top: navy merino wool sweater (top_02) [day(s): 1, 2, 3]
- bottom: navy wool trousers (bottom_01) [day(s): 1, 2]
- bottom: beige cotton twill chinos (bottom_02) [day(s): 3]
- outerwear: camel wool coat (outer_01) [day(s): 1]
- outerwear: navy technical shell jacket (outer_02) [day(s): 3]
- shoes: black leather loafers (shoes_01) [day(s): 1, 2]
- shoes: white leather sneakers (shoes_02) [day(s): 3]

Day 1 — office | cool — score 10/10
- top: navy merino wool sweater (top_02)
- bottom: navy wool trousers (bottom_01)
- shoes: black leather loafers (shoes_01)
- outerwear: camel wool coat (outer_01)
Why: Office pieces for cool weather: all-neutral palette, average warmth 4/5 vs target 4/5, includes matching outerwear.

Day 2 — smart-casual | cool — score 9/10
- top: navy merino wool sweater (top_02)
- bottom: navy wool trousers (bottom_01)
- shoes: black leather loafers (shoes_01)
Why: Smart-casual pieces for cool weather: all-neutral palette, average warmth 3.67/5 vs target 4/5, lighter than ideal (no matching outerwear).
Note: Lighter than ideal: matching outerwear exceeded the color-repeat limit.

Day 3 — casual | mild; rain: yes — score 13
- top: navy merino wool sweater (top_02)
- bottom: beige cotton twill chinos (bottom_02)
- shoes: white leather sneakers (shoes_02)
- outerwear: navy technical shell jacket (outer_02)
Why: Casual pieces for mild weather: all-neutral palette, average warmth 3/5 vs target 3/5, adds rain-friendly outerwear. Rain-friendly fabrics.
```

## Weather mapping

Defined directly in `capsule_mixer.py` so it is easy to read and edit:

| Weather | Matching season(s) | Target warmth (1–5) | Auto-outerwear? |
|---|---|---|---|
| `hot` | `summer` | `1` | no |
| `warm` | `spring`, `summer` | `2` | no |
| `mild` | `spring`, `autumn` | `3` | no (considers rain shell with `--rain`) |
| `cool` | `autumn` | `4` | yes (when matching piece exists) |
| `cold` | `winter` | `5` | yes (when matching piece exists) |

Season aliases: `spring` → `mild`, `summer` → `hot`, `autumn` → `cool`, `winter` → `cold`.

## Outfit rules and scoring

### Hard rules

- Every outfit requires exactly one `top`, one `bottom`, and one pair of `shoes`. `outerwear` and `accessory` are optional.
- Every item must match the requested occasion (`all` or includes the occasion) and at least one mapped season (`all` or includes a mapped season).
- No color may appear more than **2 times** in the same outfit.
- Never invent an item that is not in the CSV. If no valid outfit exists, explain whether the wardrobe is empty, no items match the occasion/season, a required category is missing, or every combination exceeds the color-repeat limit.
- Results are deterministic: at most **3** distinct `(top, bottom, shoes)` core outfits in single-day mode.
- The capsule packer assigns the most constrained days first, minimizing new items added to the packed list while breaking ties by outfit score and item IDs.

### Score formula

| Component | Points | How it is scored |
|---|---|---|
| Warmth match | `0`–`4` | `diff = abs(avg_warmth - target_warmth)`: `≤ 0.5` → `4`, `≤ 1.0` → `3`, `≤ 1.5` → `2`, `≤ 2.5` → `1`, else `0` |
| Color harmony | `0`–`4` | Neutrals (`white`, `black`, `navy`, `beige`, `cream`, `brown`, `camel`); any other color counts as an accent. `≤ 1` accent and `≤ 3` unique colors → `4`; `≤ 1` accent → `3`; `2` accents → `1`; `3+` accents → `0` |
| Completeness | `0`–`2` | Required core (`top` + `bottom` + `shoes`) → `1`; weather-appropriate layering (or rain shell when `--rain` is set) → `+1` |
| Rain fabric (`--rain` only) | signed | `-2` per `suede`/`linen`/`silk` item, `+2` for `technical fabric` outerwear, `+1` for `leather` shoes |

These thresholds are simple baseline assumptions for learning and comparison, not universal styling rules.

## Synthetic dataset & validation

`data/wardrobe.csv` contains 15 synthetic items (`5` tops, `4` bottoms, `3` shoes, `2` outerwear, `1` accessory) with an optional synthetic `name` column for readable labels. See `data/data_dictionary.md` for full rules.

If `name` is omitted from a custom CSV (or left blank on a row), output falls back to `color fabric (item_id)`. All errors are collected with CSV row numbers and reported together.

Do not put real purchase history, body measurements, photos, or personal wardrobe details in the public repository.

## Project structure

```text
capsule-mixer/
├── .github/
│   └── workflows/
│       └── ci.yml
├── .gitignore
├── README.md
├── capsule_mixer.py
├── pyproject.toml
├── data/
│   ├── data_dictionary.md
│   └── wardrobe.csv
└── tests/
    └── test_capsule_mixer.py
```

## Running tests & CI

```bash
python3 -m unittest discover -s tests -v
```

`pyproject.toml` configures `ruff` linting rules (`E`, `F`, `I`, `B`, `UP`), and `.github/workflows/ci.yml` runs `ruff check .`, `unittest`, and CLI smoke tests on Python `3.11` and `3.12`.

## Limitations

- The wardrobe is synthetic and tiny (15 items).
- The multi-day packer uses a simple greedy heuristic, not a global optimizer.
- Rain fabric rules and neutral-color groupings reflect simple assumptions, not expert styling advice.
- No user accounts, photos, shopping links, or real body data.
- No accuracy claims: this is an explainable, rule-based educational demo.

## فارسی — خلاصه

**Capsule Mixer** یک پروژهٔ کوچک آموزشی با پایتون (فقط با کتابخانهٔ استاندارد، بدون یادگیری ماشین یا API خارجی) است که از یک فایل CSV ساختگی از کمد لباس، تا **سه ست پیشنهادی** با دلیل و ریزامتیاز می‌سازد یا برای چند روز متوالی یک **بستهٔ کپسولی کم‌اقلام** می‌چیند.

- **ست روزانه:** `python3 capsule_mixer.py --occasion office --weather cool`
- **آگاهی از باران:** افزودن `--rain` (جریمه برای جیر/کتان/ابریشم و امتیاز مثبت برای کاپشن فنی و کفش چرمی).
- **تنوع بیشتر:** افزودن `--diverse` برای کاهش تکرار اقلام میان سه پیشنهاد برتر.
- **بسته‌بندی چندروزه:** `--plan "office:cool,smart-casual:cool,casual:mild:rain"` یا حالت تعاملی `--pack-days 3`.
- **ستون اختیاری `name`:** برچسب ساختگی خوانا؛ در صورت نبودن، از `color fabric (item_id)` استفاده می‌شود.
- **خروجی JSON و مسیر سفارشی:** `--json` و `--data path/to/wardrobe.csv`.
- **تست و CI:** `python3 -m unittest discover -s tests -v` به همراه `pyproject.toml` و `.github/workflows/ci.yml` برای اجرای خودکار `ruff` و تست‌ها روی Python 3.11 و 3.12.

داده‌ها کاملاً ساختگی هستند و این نسخه صرفاً یک نمونهٔ آموزشی قاعده‌محور است، نه مشاورهٔ حرفه‌ای استایل.

## Author & License

Created by **Dina Torabi** ([@Dinameat](https://github.com/Dinameat)). Licensed under the [GNU General Public License v3.0 or later](LICENSE) (GPL-3.0-or-later). You may use, modify and share it, including commercially, but any copy or modified version must keep the copyright notice and credit to Dina Torabi, and anything you distribute based on it must stay under the same GPL license with its source code available. You may not claim you wrote it or remove the author's name.
