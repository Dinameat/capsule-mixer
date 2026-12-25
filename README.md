# Capsule Mixer

A small, educational Python project that suggests a few outfits from a **synthetic** wardrobe CSV for a chosen occasion and weather.

> **Status:** starter concept. No code or real wardrobe data yet. This is a rule-based baseline, not a trained AI stylist or professional styling advice.

## Why this project

FitRisk explored fit and sizing data. Capsule Mixer takes the next step: turning wardrobe items into simple, explainable outfit suggestions. It is a small portfolio project for practising Python basics, CSV handling, clean rules, tests, and clear documentation. The longer-term idea connects to DINA FormAI's conversational stylist direction, but this first version stays deliberately small.

## What the first version will do

The user runs a command-line program and chooses an occasion and a weather condition. The program reads a synthetic wardrobe CSV and prints **three outfit suggestions**. Each suggestion includes the selected items and a short reason.

Example:

```text
Occasion: office
Weather: cool

Outfit 1
- top: white cotton shirt
- bottom: navy wool trousers
- shoes: black leather loafers
Why: smart-casual pieces that suit a cool office day.

Outfit 2
...
```

The first version uses transparent rules, not machine learning.

## Synthetic dataset

The repository will include a made-up `wardrobe.csv` with about 12–15 items. Do not put real purchase history, body measurements, photos, or personal wardrobe details in the public repo.

| Column | Meaning | Example |
|---|---|---|
| `item_id` | Short unique ID | `top_01` |
| `category` | `top`, `bottom`, `outerwear`, `shoes`, or `accessory` | `top` |
| `color` | Simple color name | `white` |
| `fabric` | Material name | `cotton` |
| `season` | Comma-separated seasons or `all` | `spring,summer` |
| `occasion` | Comma-separated occasions or `all` | `office,casual` |
| `warmth` | Rough warmth score from 1 (light) to 5 (warm) | `2` |

All values are invented for practice. The dataset is not a real inventory or a validated taxonomy.

## Rule-based baseline

A valid outfit needs at least:

1. One `top`
2. One `bottom`
3. One pair of `shoes`

Optional outerwear or accessories can be added later. Start with these rules:

- Every item must fit the requested occasion.
- Every item must fit the requested weather or season.
- Do not repeat the same color more than twice in one outfit.
- Prefer a small color palette, such as one neutral plus one accent.
- Return no more than three outfits.
- If the wardrobe does not contain enough matching pieces, say what is missing instead of inventing an item.
- Show a short explanation for every suggestion.

Keep the first thresholds simple and visible in code. Treat them as temporary assumptions, not universal fashion rules.

## Suggested project structure

```text
capsule-mixer/
├── README.md
├── data/
│   ├── wardrobe.csv
│   └── data_dictionary.md
├── capsule_mixer.py
└── tests/
    └── test_capsule_mixer.py
```

## Milestones

1. Write `data_dictionary.md` and create `wardrobe.csv` with 10–12 synthetic items.
2. Read the CSV in Python and validate the required columns.
3. Implement the outfit-matching rules in small functions.
4. Print three suggestions with reasons.
5. Add tests for an empty wardrobe, an unknown category, a missing occasion match, and an incomplete outfit.
6. Write a short results section with sample output and limitations.

## First session — one hour

- **Cycle 1 (25 minutes):** define the dataset fields and create 10–12 synthetic wardrobe items.
- **Break (5 minutes).**
- **Cycle 2 (25 minutes):** write `data_dictionary.md` and a short list of the first three rules you will implement.
- **Break (5 minutes).**
- **Last 5 minutes:** record what you finished, one blocker, and the single next step.

First concrete output: `data/data_dictionary.md` and `data/wardrobe.csv`.

## Limitations

- The wardrobe is synthetic and tiny.
- Rules reflect the maker's assumptions, not expert styling advice.
- Color names and fabric categories are simplified.
- No user accounts, photos, shopping links, or real body data.
- No accuracy claims: this is an explainable rule-based demo.

## فارسی — خلاصه

**Capsule Mixer** یک پروژهٔ کوچک آموزشی با پایتون است که از یک فایل CSV ساختگی از کمد لباس، برای یک موقعیت و آب‌وهوای مشخص سه ست پیشنهادی با دلیل بیرون می‌دهد. نسخهٔ اول قاعده‌محور است و از یادگیری ماشین استفاده نمی‌کند.

داده‌ها باید کاملاً ساختگی باشند و هیچ اطلاعات واقعی کمد، خرید یا اندازه‌های بدن در مخزن عمومی قرار نگیرد. اولین قدم این است که `data_dictionary.md` نوشته شود و ۱۰ تا ۱۲ قلم لباس ساختگی در `wardrobe.csv` ثبت شود. در هر جلسه یک خروجی کوچک بساز، مستند و commit کن و نتیجه و قدم بعدی را ثبت کن.
