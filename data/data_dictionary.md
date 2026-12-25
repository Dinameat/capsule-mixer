# Capsule Mixer — Data Dictionary

## About this dataset

- **File:** `data/wardrobe.csv`
- **Rows:** 15 wardrobe items (one header row + 15 data rows)
- **Format:** UTF-8 CSV, comma-separated, with a header row
- **Status:** 100% synthetic. Every item, color, fabric, and score was invented for practice. It is not a real wardrobe, a real product catalog, or expert-validated styling data.
- **Privacy:** Do not replace this file with real wardrobe items, purchase history, photos, body measurements, or other personal data in the public repository.

## Columns

| Column | Type | Required | Allowed values / format | Example | Notes |
|---|---|---|---|---|---|
| `item_id` | string | yes | `top_01`–`top_05`, `bottom_01`–`bottom_04`, `shoes_01`–`shoes_03`, `outer_01`–`outer_02`, `acc_01` | `top_01` | Unique, lowercase, no spaces. Prefix matches the category. |
| `name` | string | no | Free text, lowercase | `white cotton shirt` | Optional synthetic label for friendlier CLI output. If omitted or blank, output falls back to `color fabric (item_id)`. |
| `category` | string | yes | `top`, `bottom`, `outerwear`, `shoes`, `accessory` | `top` | Lowercase only. No synonyms such as `shirt`, `pants`, or `footwear`. |
| `color` | string | yes | `white`, `navy`, `beige`, `black`, `olive`, `blue`, `cream`, `brown`, `camel`, `burgundy` | `white` | One simple lowercase color name per item. No color codes or multi-color values. |
| `fabric` | string | yes | Free text, lowercase | `merino wool` | Main material only. Keep it short; do not list percentages or care instructions. |
| `season` | string | yes | `all` **or** one or more of `spring`, `summer`, `autumn`, `winter`, comma-separated, no spaces | `autumn,winter` | `all` means suitable year-round. Never mix `all` with specific seasons. |
| `occasion` | string | yes | `all` **or** one or more of `office`, `casual`, `smart-casual`, comma-separated, no spaces | `office,smart-casual` | `all` means suitable for every occasion. Never mix `all` with specific occasions. |
| `warmth` | integer | yes | `1`–`5` | `2` | Rough warmth score, not a temperature. See scale below. |

### Warmth scale

| Score | Meaning | Typical example in this file |
|---|---|---|
| 1 | Very light | `top_04` black ribbed cotton top |
| 2 | Light | `top_01` white cotton shirt |
| 3 | Medium | `bottom_02` beige cotton twill trousers |
| 4 | Warm | `top_02` navy merino wool sweater |
| 5 | Very warm | `outer_01` camel wool coat |

The scale is an invented, rough guide for the matching rules. It is not a fabric-performance measurement.

## What is in the file

| Category | Count | Items |
|---|---|---|
| `top` | 5 | `top_01`–`top_05` |
| `bottom` | 4 | `bottom_01`–`bottom_04` |
| `shoes` | 3 | `shoes_01`–`shoes_03` |
| `outerwear` | 2 | `outer_01`–`outer_02` |
| `accessory` | 1 | `acc_01` |
| **Total** | **15** | |

## Data-quality rules

Use these checks in the loader and in tests:

1. The header must contain all required columns in order (`item_id`, `category`, `color`, `fabric`, `season`, `occasion`, `warmth`) and may optionally include `name`. No unknown or duplicate columns are allowed.
2. `item_id` must be non-empty and unique.
3. `category` must be one of the five allowed values.
4. `season` and `occasion` must be either `all` or a comma-separated list of allowed lowercase values with no spaces.
5. `warmth` must be an integer from 1 to 5.
6. No required cell may be empty. Reject the row with a clear error instead of guessing a value. An optional `name` cell may be blank.
7. Keep all values lowercase so matching is simple and predictable.

## How the first version uses the data

An outfit is valid only if the wardrobe contains at least one `top`, one `bottom`, and one pair of `shoes` that match the requested occasion and weather. `outerwear` and `accessory` are optional extras.

- An item matches an occasion if its `occasion` is `all` or contains the requested occasion.
- An item matches a season if its `season` is `all` or contains the requested season.
- Do not repeat the same color more than twice in one outfit.
- Return at most three outfits, each with a short reason.
- If no complete outfit exists, say which category is missing for that request.

The weather-to-season mapping (for example, "cool" to `autumn` or `spring`) belongs in the program code, not in this CSV. Keep that mapping visible and easy to change.

## Sample queries that should work with this file

| Request | Expected result |
|---|---|
| Occasion `office`, season `autumn` | At least 3 valid outfits from `top_01`/`top_02`, `bottom_01`/`bottom_02`, and `shoes_01`/`shoes_03` |
| Occasion `office`, season `winter` | At least 3 valid outfits; `top_03`, `bottom_04`, and `shoes_02` should not appear |
| Occasion `casual`, season `summer` | At least 3 valid outfits; `shoes_01` and `bottom_01` should not appear |
| Occasion `casual`, season `autumn` | At least 3 valid outfits from `top_02`/`top_05`, `bottom_02`/`bottom_03`, and `shoes_02`/`shoes_03` |
| Occasion `formal`, season `summer` | No outfit; report that no items match the `formal` occasion |

These are expectations for the synthetic data only. They do not validate real styling advice.

## فارسی — خلاصه

فایل `wardrobe.csv` شامل ۱۵ قلم لباس کاملاً ساختگی است: ۵ بالاتنه، ۴ پایین‌تنه، ۳ کفش، ۲ لباس بیرونی و ۱ اکسسوری. ستون‌ها شامل شناسه، دسته، رنگ، پارچه، فصل، موقعیت و نمرهٔ گرمی است. مقادیر فصل و موقعیت را با کاما و بدون فاصله بنویس؛ اگر لباس در همهٔ فصل‌ها یا موقعیت‌ها مناسب است، مقدار `all` را قرار بده. هیچ اطلاعات واقعی کمد، خرید یا اندازه‌های بدن را در این فایل عمومی وارد نکن. این داده‌ها فقط برای تمرین کدنویسی و تست قاعده‌های Capsule Mixer هستند.
