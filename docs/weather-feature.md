# Wafra Weather Feature — Technical Documentation

**Scope:** the weather feature as merged into `main` (PR #13 merge `c1122c2`, 26 November 2026).
It covers the backend (`backend/forecasting/`), the API contract, the field-work suitability
indicator, the farmer app's weather card, and the test results. The development history is kept
in [`build-roadmap.md`](../build-roadmap.md).

---

## 1. Overview

- **What it does:** shows a farmer today's daily weather for the farm's registered city and
  region, plus a **field-work suitability indicator**: whether today's weather suits general
  field work (suitable / not suitable / unknown), with a short Arabic explanation.
- **Who can use it:** farmers only. Buyers get `403 FARMERS_ONLY` from `GET /api/weather`.
  The regions/cities list (`GET /api/weather/locations`) is public, because registration for
  both farmers and buyers uses it.
- **Data source:** [Open-Meteo](https://open-meteo.com/) Forecast API (CC BY 4.0). The app
  always shows `Weather data: Open-Meteo.com` on the weather card.
- **Main design decisions:**
  - Weather is fetched on demand when a farmer opens the screen; there is no scheduled job.
  - One `Weather` row per `City - Region` location, updated in place.
  - Once today's data is saved for a location, that row is reused for the rest of the Riyadh
    day without calling Open-Meteo. If a fetch or save fails, the next request on the same
    day tries again, so a location can have more than one request on a day with failures.
  - No weather condition or weather code is stored or returned.
  - The field-work rules and all their Arabic texts live in a rules file with documented
    evidence, limitations and sources (section 6).
  - Weather is **not** an input to demand forecasting or to harvest recommendations.

## 2. Files

### Backend (`backend/forecasting/`)

| File | Role |
|---|---|
| `weather.py` | Cities CSV loading and lookup, Riyadh date, Open-Meteo request and validation, saving the `Weather` row, statuses |
| `weather_responses.py` | Pure response builders (`weather_body`, `weather_error`, `locations_body`, `locations_error`) and the `ErrorInfo` errors |
| `weather_views.py` | `weather_view` and `locations_view`: authentication, farmer check, rate limits, the `fieldWork` result |
| `location_validation.py` | `check_location(*, region, city)` for exact region/city validation (used by `accounts`) |
| `weather_rules.json` | The four field-work rules (version 2), the Arabic messages and status labels, with evidence, limitations and sources |
| `weather_rules.py` | Rules engine: validates the JSON, evaluates today's values, builds the Arabic message, never raises to the view |
| `urls.py` | Routes `weather` and `weather/locations` (included under `api/`) |
| `test_weather.py`, `test_weather_db.py`, `test_weather_responses.py`, `test_location_validation.py`, `test_weather_views.py`, `test_weather_rules.py` | Tests (section 9) |

Data file: `backend/data/reference/selected_cities_25_percent.csv` (supervisor-approved 25%
sample: 1,045 city-region pairs in 13 regions).

### Frontend (`frontend/src/`)

| File | Role |
|---|---|
| `services/weatherApi.ts` | `getWeather()` and the `useWeather()` hook (loading, refresh, errors, `fieldWork`); the `FieldWork` type |
| `components/farmer/WeatherCard.tsx` | The weather card, the field-work box and the location-fix window |
| `app/(farmer)/fhome.tsx` | Farmer Home: places the card, pull-to-refresh, refresh pill, reload on focus, logout on `UNAUTHORIZED` (restructured in PR #15 with the shared `FarmerHeader`; see section 8) |
| `components/LocationFields.tsx` | Region and city pickers fed by `GET /api/weather/locations` |

### Owned by the accounts app (used by the weather feature)

- `account_from_request`, `ApiError` and the `@endpoint` decorator (method check, then rate limit).
- `POST /api/auth/register` and `PATCH /api/auth/me/location`, both validated with
  `check_location`.

## 3. Backend data flow

`weather_view` → `weather.get_weather_for_farmer(farmer)` → `get_weather_for_location(city, region)`:

1. **Location lookup.** The farmer's `city` and `region` are looked up in the in-memory cities
   data (whitespace trimmed and collapsed; letters are never changed). No match → status
   `unavailable` with no location.
2. **Fast path.** If the stored row for that location has `weather_date` ≥ today (Riyadh),
   it is returned as `current` and Open-Meteo is not called.
3. **Fetch.** Otherwise one request is sent to `https://api.open-meteo.com/v1/forecast` with
   `forecast_days=1`, `timezone=Asia/Riyadh`, `temperature_unit=celsius`,
   `wind_speed_unit=kmh`, `precipitation_unit=mm` and a 10-second timeout.
4. **Validation.** The response is rejected (nothing saved) unless:
   - its date equals today's Riyadh date;
   - all seven values are finite numbers;
   - humidity is 0–100, precipitation ≥ 0, wind ≥ 0, sunshine 0–86,400 seconds;
   - minimum ≤ average ≤ maximum temperature.
5. **Save.** The location's row is updated, or created if missing:
   - a row with a newer `weather_date` is never overwritten (midnight guard in the `UPDATE`);
   - unique-constraint conflicts are identified by constraint name;
   - a `weather_id` collision is retried once with a new ID (`W` + 9 hex characters).
6. **Statuses:**
   - `current`: the returned row is for today;
   - `outdated`: fetching or saving failed and an older row exists (returned unchanged);
   - `unavailable`: no usable row (unknown location, or nothing stored and the fetch or save failed).
7. **Field work.** For `current` weather only, `weather_rules.get_field_work(weather)` evaluates
   today's stored values (section 6). For `outdated` weather the result is `null`.

### Daily variables and units

| Open-Meteo variable | `Weather` field | API key | Unit |
|---|---|---|---|
| `temperature_2m_mean` | `temperature_avg` | `temperatureAvg` | °C (air at 2 m) |
| `temperature_2m_max` | `temperature_max` | `temperatureMax` | °C |
| `temperature_2m_min` | `temperature_min` | `temperatureMin` | °C |
| `relative_humidity_2m_mean` | `humidity_avg` | `humidityAvg` | % |
| `wind_speed_10m_max` | `wind_speed_kmh` | `windSpeedKmh` | km/h (daily maximum at 10 m) |
| `precipitation_sum` | `precipitation_mm` | `precipitationMm` | mm |
| `sunshine_duration` | `sunlight_hours` | `sunlightHours` | hours (converted from seconds, not rounded) |

## 4. API contract

All errors use the accounts format `{"error": {"code": "...", "message": "..."}}` with an
Arabic message. Paths have no trailing slash (`/api/weather/` returns 404).

### `GET /api/weather`

- **Authentication:** `Authorization: Bearer <token>`; farmers only.
- **Location:** always taken from the account; query parameters are ignored.
- **Rate limit:** 120 requests per IP per 15 minutes (`weather` counter). A wrong method
  returns 405 before the limit is counted.

**200 response:**

```json
{
  "weather": {
    "status": "current",
    "location": "الرياض - منطقة الرياض",
    "weatherDate": "2026-07-15",
    "source": "Open-Meteo",
    "temperatureAvg": 33.0,
    "temperatureMax": 41.0,
    "temperatureMin": 25.0,
    "humidityAvg": 20.0,
    "windSpeedKmh": 12.0,
    "precipitationMm": 0.0,
    "sunlightHours": 10.5
  },
  "fieldWork": {
    "status": "not_suitable",
    "label": "غير مناسب",
    "reasons": ["heat"],
    "message": "الظروف الجوية اليوم غير مناسبة للعمل الميداني بسبب ارتفاع درجة الحرارة في ساعات الذروة. تجنّب العمل خلال ساعات الحرارة المرتفعة، ونفّذ الأعمال في الصباح الباكر أو المساء، مع توفير الماء والظل والاستراحات."
  }
}
```

(Example values for a hot day. `status` is `current` or `outdated`; measurement values are not rounded.)

- **`fieldWork`:**
  - `status`: `suitable`, `not_suitable` or `unknown` (section 6).
  - `label`: the Arabic status label: «مناسب», «غير مناسب» or «غير محدد».
  - `reasons`: the matched rule IDs in priority order (`frost`, `heat`, `wind`, `rain`); `[]`
    when the status is `suitable` or `unknown`.
  - `message`: the complete Arabic text to show.
  - `null` when the weather is `outdated` (no assessment for an old day), or when the rules file
    cannot be loaded (the error is logged; the weather is still returned with status 200).
- The `recommendations` key used before F3 no longer exists.

**Errors:**

| HTTP | `code` | When | Source |
|---|---|---|---|
| 401 | `UNAUTHORIZED` | Missing or invalid token | accounts |
| 403 | `FARMERS_ONLY` | Logged in, not a farmer: «خدمة الطقس متاحة للمزارعين فقط.» | `weather_views.py` |
| 405 | `METHOD_NOT_ALLOWED` | Any method other than GET | accounts |
| 422 | `LOCATION_NOT_SUPPORTED` | The account's city-region pair is not in the cities data: «موقع مزرعتك غير مدعوم حاليًا في خدمة الطقس. يرجى التأكد من المدينة والمنطقة المسجلتين في حسابك.» | `weather_responses.py` |
| 429 | `TOO_MANY_REQUESTS` | Rate limit exceeded | accounts |
| 503 | `WEATHER_UNAVAILABLE` | No usable weather, or the cities data could not be loaded: «تعذر تحميل بيانات الطقس حاليًا. يرجى المحاولة لاحقًا.» | `weather_responses.py` |

Error responses never contain a `fieldWork` key.

### `GET /api/weather/locations`

- **Public:** no token needed; a token, if sent, is not checked.
- **Rate limit:** 120 requests per IP per 15 minutes (`locations` counter, separate from `weather`).
- **200 response:** `{"regions": [{"region": "...", "cities": ["...", ...]}, ...]}`.
  Regions and cities are sorted alphabetically; أ/إ/آ sort as ا, but names are returned exactly
  as stored. Currently 13 regions and 1,045 cities.
- **Error:** 503 `LOCATIONS_UNAVAILABLE`: «تعذر تحميل قائمة المناطق والمدن. يرجى المحاولة لاحقًا.»

### `PATCH /api/auth/me/location` (accounts)

Saves a new region and city for the logged-in account, validated with `check_location`. The
weather card uses it to fix unsupported locations.

## 5. Location handling

- **Stored format:** `City - Region` (built only by `build_location`), unique per `Weather` row.
- **Validation for registration and updates** (`check_location`): exact, character-for-character
  match against the locations list; non-string input is invalid; unloaded cities data gives
  `LOCATION_UNAVAILABLE`. Used for both farmers and buyers.
- **Cities data loading:** read and validated as a whole (required columns, coordinates,
  `Location` column consistency, no duplicates). At most two load attempts per process; a
  failure is logged and leaves no partial data.
- **Old free-typed locations:** accounts created before validation may hold a pair that is not
  in the list. They get `422 LOCATION_NOT_SUPPORTED`, and the app offers «تعديل الموقع» to pick
  a valid region and city (verified in Stage 7, T7).

## 6. Field-work suitability indicator

A daily screening signal: does today's weather suit general field work? It replaces the
general recommendations of R0–R4 (approved by the supervisor). It is based on today's stored
daily values only; it is not a measurement of conditions in the field.

### Decision logic

| Status | Label | When |
|---|---|---|
| `not_suitable` | «غير مناسب» | At least one factor reaches its threshold. Field work is unsuitable for all or part of the day; the advice for each factor says what to avoid (for heat, only the peak heat hours). This applies even if another value is missing. |
| `unknown` | «غير محدد» | No factor is met, but at least one value the rules test is missing or not a finite number. **Missing data is never shown as suitable.** |
| `suitable` | «مناسب» | All four values are present and none reaches its threshold. |

The values checked for `unknown` are taken from the fields the rules use, not from a fixed
list. The stored `Weather` fields are all required, so in practice `unknown` only occurs if the
data passed to the engine is incomplete; it is fully covered by the automated tests.

### Thresholds

All four thresholds are **adapted**: each comes from a source written for a narrower purpose, a
different measurement, or a non-agricultural setting, and is applied here as a general daily
screening level.

| Priority | `id` | Field | Condition |
|---|---|---|---|
| 1 | `frost` | `temperature_min` | ≤ 0 °C |
| 2 | `heat` | `temperature_max` | ≥ 35 °C |
| 3 | `wind` | `wind_speed_kmh` | ≥ 50 km/h |
| 4 | `rain` | `precipitation_mm` | ≥ 5 mm |

The rule ID `frost` is part of the API (`reasons`); the farmer sees the wording «انخفاض حاد في
درجة الحرارة».

### Arabic texts (exact, from `weather_rules.json`)

| Key | Text |
|---|---|
| Suitable | «لا توجد عوائق جوية أمام العمل الميداني اليوم. تابع الظروف خلال اليوم.» |
| Unknown | «بيانات الطقس لليوم غير مكتملة، لذا تعذّر تقييم ملاءمة العمل الميداني. تابع الظروف في مزرعتك.» |
| Not-suitable opening | «الظروف الجوية اليوم غير مناسبة للعمل الميداني بسبب {reasons}.» |

| Rule | Reason (`reason_ar`) | Advice (`advice_ar`) |
|---|---|---|
| `frost` | «انخفاض حاد في درجة الحرارة» | «احرص على حماية المحاصيل الحساسة، وأجّل الحصاد حتى ترتفع درجة الحرارة.» |
| `heat` | «ارتفاع درجة الحرارة في ساعات الذروة» | «تجنّب العمل خلال ساعات الحرارة المرتفعة، ونفّذ الأعمال في الصباح الباكر أو المساء، مع توفير الماء والظل والاستراحات.» |
| `wind` | «الرياح القوية» | «أجّل العمل في المناطق المكشوفة حتى تهدأ الرياح، واحذر الغبار وتطاير المواد والأغطية.» |
| `rain` | «الأمطار المتوقعة» | «أجّل الأعمال التي تتطلب دخول الآليات إلى الحقل حتى تجف التربة بما يكفي.» |

**How a not-suitable message is built:** the opening, with the matched reasons joined by « و» in
priority order, followed by each matched rule's advice in the same order. Example for wind and
rain together:

> الظروف الجوية اليوم غير مناسبة للعمل الميداني بسبب الرياح القوية والأمطار المتوقعة. أجّل العمل في المناطق المكشوفة حتى تهدأ الرياح، واحذر الغبار وتطاير المواد والأغطية. أجّل الأعمال التي تتطلب دخول الآليات إلى الحقل حتى تجف التربة بما يكفي.

### Evidence, limitations and sources per rule

#### 1. Sharp temperature drop (`frost`), `temperature_min` ≤ 0 °C

- **Evidence:** FAO describes the common practical definition of frost as an air temperature of 0 °C or lower. Penn State Extension advises that frozen fruit should not be touched or moved until fully thawed, which may take several hours after air temperature rises above freezing; WSU Tree Fruit summarises the same guidance.
- **Limitations:** Adapted: the 0 °C value is a meteorological frost definition, and the harvest-handling guidance concerns fruit that is actually frozen, not a temperature trigger. 0 °C is a warning level, not a damage threshold: fruit tissue usually freezes slightly below 0 °C and sensitivity varies by crop and stage. The handling sources concern tree fruit (apples). The daily minimum gives no timing or duration.
- **Sources:**
  - [FAO (2005) Frost Protection: fundamentals, practice and economics, Ch. 1](https://www.fao.org/4/y7223e/y7223e07.htm) (primary)
  - [Penn State Extension: Fruit Harvest - Handling of Frozen Apples](https://extension.psu.edu/fruit-harvest-handling-of-frozen-apples) (primary)
  - [WSU Tree Fruit: Apple frost damage during harvest](https://treefruit.wsu.edu/?p=16199) (secondary)

#### 2. Heat (`heat`), `temperature_max` ≥ 35 °C

- **Evidence:** Cal/OSHA Title 8 §3395 requires high-heat procedures when the temperature equals or exceeds 95 °F (35 °C); agriculture is one of the industries covered. The procedures include water, shade, rest and work-schedule adjustment.
- **Limitations:** Adapted from an occupational heat-safety standard for outdoor workers, not a crop or agronomic threshold. It is a trigger for precautions, not a stop-work level: the concern is the peak heat hours, not the whole day. Air temperature only: no humidity, sun or workload, so no heat index. In much of Saudi Arabia this threshold is reached on most summer days.
- **Sources:**
  - [Cal/OSHA: Title 8 §3395 Heat Illness Prevention in Outdoor Places of Employment](https://www.dir.ca.gov/title8/3395.html) (primary)
  - [Cal/OSHA: Frequently Asked Questions Related to Outdoor Heat Illness Prevention](https://www.dir.ca.gov/DOSH/heatIllnessQA.html) (primary)

#### 3. Strong wind (`wind`), `wind_speed_kmh` ≥ 50 km/h

- **Evidence:** Saudi NCM alerts associate 50-59 km/h winds with near-zero horizontal visibility. US OSHA treats winds above 48.3 km/h (30 mph) as high wind when work involves material handling. Two independent sources agree at about 50 km/h.
- **Limitations:** Adapted from meteorological alert levels and an occupational definition; no agricultural source defines a general field-work wind limit. NCM wording is not consistent: some alerts call 50-59 km/h 'strong' (شديدة), others use the same word for 40-49 km/h, so a day with a 40-49 km/h 'strong wind' alert is still shown as suitable. The NCM evidence comes from news reports of NCM alerts, not from an NCM page defining the levels. CFA Victoria advises stopping machine harvesting of dry crops at about 35 km/h because of fire risk; that stricter, activity-specific limit is not applied here. The value is the daily maximum at 10 m, with no timing or gusts.
- **Sources:**
  - [Okaz: NCM alert, strong winds 50-59 km/h on Jeddah with near-zero visibility](https://www.okaz.com.sa/ampArticle/2143161) (secondary)
  - [Okaz: NCM alert, strong winds 40-49 km/h on Hail](https://www.okaz.com.sa/local/na/2236986) (secondary)
  - [US eCFR: 29 CFR 1926.968 Definitions (high wind)](https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1926/subpart-V/section-1926.968) (primary)
  - [Nevada OSHA: High Winds Guidance for Nevada Businesses](https://dir.nv.gov/uploadedFiles/dirnvgov/content/OSHA/Guidance/High%20Winds%20Guidance.pdf) (secondary)
  - [CFA Victoria: Harvest fire safety](https://www.cfa.vic.gov.au/plan-prepare/how-to-prepare-your-property/farms/harvest-fire-safety) (primary)

#### 4. Rain (`rain`), `precipitation_mm` ≥ 5 mm

- **Evidence:** Peer-reviewed Brazilian workable-day studies treat a day as suitable for field operations with machinery when daily rainfall is below 5 mm, together with soil moisture between 40 and 90% of available water; a UNESP sugarcane study also uses a rainfall-only criterion. Teagasc advises that field traffic is safe from irreversible compaction one or two days after rain, depending on intensity.
- **Limitations:** Adapted: in the studies, 5 mm is used mainly together with soil moisture (not available here), for machinery work, in humid regions; here it is applied alone as a general field-work level. Arid sandy soils dry faster. The daily total gives no timing. Light rain below 5 mm can still wet produce and is not flagged.
- **Sources:**
  - [Monteiro et al. (2014) Working days for soil management as a function of rainfall and soil moisture in different Brazilian regions, Rev. Ambiente & Água](https://www.scielo.br/j/ambiagua/a/WHmBBRjbGDsFCpHDTCsvrpq/abstract/?lang=en) (primary)
  - [UNESP repository: Number of workable days for sugarcane in Brazil considering the water balance](https://educapes.capes.gov.br/handle/11449/299083) (primary)
  - [Teagasc: Finding a suitable soil moisture range for safe field operations in grassland](https://teagasc.ie/news--events/daily/finding-a-suitable-soil-moisture-range-for-safe-field-operations-in-grassland/) (primary)

Each source is marked `primary` (the issuing body or the original study) or `secondary`
(reporting or guidance that restates another body's figure).

### How the engine works (`weather_rules.py`)

- **Matching:** a rule matches when all of its conditions hold. A condition on a missing or
  non-finite value does not hold. All matched rules are reported (at most four).
- **Status:** at least one match → `not_suitable`; otherwise `unknown` if any field the rules
  test is missing or not a finite number (or the weather is not an object); otherwise `suitable`.
- **Message:** built as described above. `{reasons}` is filled with `str.replace`, so braces
  elsewhere in the texts are kept as they are.
- **Validation:** the whole file is rejected (`RulesError`) if anything is invalid, for example:
  - `version` is not the integer 2 (booleans, `2.0` and `"2"` are rejected);
  - `messages` is not an object with the three non-empty texts, or the opening does not contain
    `{reasons}` exactly once;
  - `status_labels_ar` does not have a non-empty label for each of the three statuses;
  - a rule misses a required key (`id`, `priority`, `conditions`, `reason_ar`, `advice_ar`,
    `evidence`, `limitations`, `sources`), or has an empty text;
  - `field` is not one of the seven `Weather` measurement fields, or is not a string;
  - `operator` is not one of `>=`, `>`, `<=`, `<`, or is not a string;
  - `value` is not a finite number; `priority` is not an integer;
  - ids or priorities are duplicated, or a source has no title or URL.
- **Loading:** the file is read once per process after the first successful load. A failed
  load is logged and not cached, so the next request tries again.
- **Fail-safe:** `get_field_work()` never raises; on any rules problem it returns `None`, which
  the API sends as `fieldWork: null`.
- `evidence`, `limitations` and `sources` never leave the backend.

### Considered but not adopted

| Candidate | Decision | Reason |
|---|---|---|
| Wind 35 km/h (CFA Victoria) | Not applied | Specific to fire risk when machine-harvesting dry crops; too strict as a general field-work limit (recorded in the wind limitations) |
| Rain 1 mm | Not applied | A climate "wet day" definition, not an agricultural one |
| Rain 2.5 mm or 10 mm | Not applied | Used only together with soil moisture, or for outdoor work in general; 5 mm has the most direct agricultural support |
| Heat 40 °C (previous rule) | Replaced by 35 °C | 35 °C follows the occupational high-heat trigger for agriculture |
| R0–R4 general recommendations (frost, heat ≥ 40 °C, spraying wind > 16 km/h, rain ≥ 5 mm irrigation reminder) | Replaced in F3 | Replaced by the field-work indicator with the supervisor's approval |

## 7. Changing the rules safely

1. Work on a feature branch, never directly on `main`.
2. **Wording only:** edit `messages`, `status_labels_ar`, or a rule's `reason_ar` / `advice_ar`.
   Keep them consistent with the rule's `evidence` and `limitations`. The opening must keep
   `{reasons}` exactly once.
3. **Thresholds, conditions or a new rule:** record the evidence, update `limitations` and
   `sources` (with `type`), and give the rule a unique `id` and `priority`. The allowed fields are
   the seven `Weather` fields listed in section 3. A new `id` also changes the possible values of
   `reasons` in the API.
4. Update `test_weather_rules.py`: it checks the shipped file, the thresholds and the **exact
   texts** (`APPROVED_MESSAGES`, `APPROVED_LABELS`, `APPROVED_REASONS`, `APPROVED_ADVICE`), so any
   wording, threshold or rule change needs its tests updated too.
5. Run:
   ```powershell
   python manage.py test forecasting.test_weather_rules forecasting.test_weather_views --keepdb
   ```
6. A broken file does not break the weather screen (`fieldWork` becomes `null` and the box is
   hidden), but it is logged as an error and must be fixed.

## 8. Farmer app behaviour

### Loading and refreshing (`useWeather`, `fhome.tsx`)

- The weather loads once when Home opens.
- Coming back to Home reloads it only if the last load was more than 30 seconds ago.
- **Pull-to-refresh:** the standard refresh control, plus a manual check (pull past 80 points on
  iOS). A `busy` guard ensures only one request runs at a time. While refreshing, a pill
  «جاري تحديث الطقس...» shows at the top for at least 0.7 seconds.
- `UNAUTHORIZED` logs the farmer out and returns to the login screen.
- Errors that do not come from the server show «تعذر الاتصال بالخادم. تحقق من اتصالك بالإنترنت
  وحاول مرة أخرى.»; server errors show the server's Arabic message.
- `LOCATION_NOT_SUPPORTED` clears any previous weather and field-work result.

`fhome.tsx` was restructured in PR #15 (shared `FarmerHeader`). Pull-to-refresh was used and
worked in the F3 + F4 app test (section 9); the refresh pill and reload-on-focus were not
re-checked after PR #15.

### Weather card states (`WeatherCard.tsx`)

| State | What the farmer sees |
|---|---|
| Loading (nothing loaded yet) | Spinner and «جاري تحميل الطقس...» |
| `current` | Location; average temperature (1 decimal) with a coloured thermometer; «متوسط الرطوبة», «أقصى رياح»; «أمطار اليوم» only when `precipitationMm` > 0; the field-work box |
| `current`, `fieldWork` is `null` | Weather values, no field-work box |
| `outdated` | Weather values, no field-work box, note «تعذر تحديث طقس اليوم. آخر تحديث: …» (date as e.g. «23 نوفمبر 2026») and «إعادة المحاولة» |
| Error, weather already shown | The error note and «إعادة المحاولة»; see the note on failed requests below |
| Error, nothing loaded | Error message; «تعديل الموقع» for `LOCATION_NOT_SUPPORTED`, otherwise «إعادة المحاولة» (none for `UNAUTHORIZED`) |
| Always | `Weather data: Open-Meteo.com` |

- **Field-work box:** title «توصيات العمل الميداني», then the server's `label` with an icon and
  colour by `status` (`suitable` green check, `not_suitable` red ✕, `unknown` yellow question
  mark), then the server's `message`. No Arabic field-work text is stored in the app.
- **Thermometer colour** (from `temperatureAvg`, limits in `TEMPERATURE_LIMITS`): below 15 °C blue;
  15–30 °C white; above 30 °C orange; 38 °C and above red; missing value white.
- **Location fix:** «تعديل الموقع» opens a window with the region and city pickers. «حفظ» calls
  `PATCH /api/auth/me/location`, then the weather reloads.
- **Failed requests:** when a weather request fails, the app's behaviour depends on the current
  location and the available weather data. The retention of previously displayed weather data
  and field-work suitability should not be assumed for location changes unless verified through
  testing. (In the F3 + F4 app test, with an unchanged location, the last result stayed visible;
  section 9, test 5.)

## 9. Testing

### Automated tests

| File | Tests | Database |
|---|---|---|
| `test_weather.py` | 73 | No |
| `test_weather_db.py` | 21 | Yes (`test_neondb` on `dev-weather`) |
| `test_weather_responses.py` | 35 | No |
| `test_location_validation.py` | 16 | No |
| `test_weather_views.py` | 29 | Yes |
| `test_weather_rules.py` | 58 | No |
| **Weather total** | **232** | |
| `accounts` tests (teammates) | 66 | Yes |

Recorded results:

- **Field-work tests: 87 passed** (58 in `test_weather_rules.py` + 29 in `test_weather_views.py`),
  including after the shorter Arabic texts (`dae3995`).
- **Full suite on F3 + PR #15 combined (before merging): 298 passed** (232 weather + 66 accounts),
  `python manage.py test --keepdb`, 26 November 2026.
- Earlier history: 268 at R3 (recommendations); 285 for F3 alone, with one unrelated `accounts`
  failure (`Fodder` category) that was fixed in PR #15.

How to run:

```powershell
cd backend
python manage.py test --keepdb
python manage.py test forecasting.test_weather_rules forecasting.test_weather_views --keepdb
```

- `--keepdb` is required: the Neon pooler does not allow Django to drop the test database.
- Database tests only run when the host is the allowlisted `dev-weather` pooled host; any other
  host stops the run.
- Open-Meteo is never called by the tests.

### F3 + F4 app test on a phone (26 November 2026)

**Setup:** a local test branch combining F3 and PR #15 (never pushed); backend `runserver` on
`dev-weather` (database `neondb`); app in Expo Go on an iPhone; a test farmer account registered
during the test (`البكيرية - منطقة القصيم`). Real weather that day: max 28.0 °C, min 12.2 °C,
wind 16.9 km/h, rain 0 mm.

| # | Test | Result |
|---|---|---|
| 1 | Real weather: «مناسب» with the suitable message | Pass |
| 2 | Stored max temporarily set to 36 °C: «غير مناسب» with the heat reason and advice; long text wraps inside the box | Pass |
| 3 | Wind 55 km/h and rain 6 mm: both reasons in priority order and both advice sentences; «أقصى رياح 55» and «أمطار اليوم 6 مم» shown | Pass |
| 4 | Min −1 °C: the cold-weather reason and advice | Pass |
| 5 | Server unreachable: last result kept, with the network note and «إعادة المحاولة» | Pass |
| — | Restore: the row set back to the real values (28.0 / 12.2 / 16.9 / 0.0) | Done |
| — | `unknown` | Not run: stored `Weather` fields cannot be empty; covered by automated tests |
| — | `outdated` | Not run (requires blocking Open-Meteo); covered by automated view tests |

Tests 2–4 edited only the test location's stored row on `dev-weather`, with team approval. They
used the F3 wording before it was shortened (`dae3995`); the current wording is in section 6.

### Stage 7: end-to-end test on a phone (23 November 2026, before F3)

Run on `dev-weather` with the app in Expo Go on an iPhone, testing the R0–R4 recommendations
that F3 later replaced.

| # | Test | Result |
|---|---|---|
| T1 | Real weather shown (24.3 °C average, 25% humidity, 7.4 km/h wind), white thermometer, no rain item, Open-Meteo attribution | Pass |
| T2 | Empty-day recommendations line on a day matching no rule | Pass |
| T3 | Pull-to-refresh: pill shown, exactly one `GET /api/weather` per pull | Pass |
| T4 | Stored values temporarily set to max 41 °C, wind 30 km/h, rain 8 mm: heat, wind and rain recommendation rows; orange thermometer; «أمطار اليوم 8 مم» | Pass |
| T5 | Stored values temporarily set to min −1 °C: frost recommendation row only, blue thermometer | Pass |
| T6 | Restore: test row deleted; real weather fetched again | Pass |
| T7 | Unsupported location: 422 message and «تعديل الموقع»; region and city saved; weather loaded | Pass |
| T8 | Backend stopped: Arabic network note with weather kept; after restart, «إعادة المحاولة» cleared it | Pass |
| — | `outdated` day on the phone | Not run (requires blocking Open-Meteo); covered by automated view tests |

## 10. Known limitations and open items

- **Daily values only:** the indicator uses today's daily maximum and minimum temperature, total
  rain and maximum wind at 10 m. It has no timing within the day, soil moisture, humidity, sun or
  workload, so it is a screening signal, not a field measurement.
- **Adapted thresholds:** all four thresholds are adapted from sources written for other purposes
  (section 6).
- **Heat:** 35 °C is reached on most summer days in much of Saudi Arabia, so «غير مناسب» will be
  common then; the advice is to avoid the peak hours, not the whole day.
- **Wind:** NCM wording is not consistent; a day with a 40–49 km/h "strong wind" alert is shown as
  suitable.
- **Cold:** 0 °C is a warning level, not a damage threshold, and the minimum usually occurs
  around dawn.
- **Rain:** light rain below 5 mm is not flagged.
- **Today only:** `forecast_days=1`; no forecast for tomorrow.
- **No weather condition or code** is stored or returned.
- **City coverage:** the 1,045-pair sample; other pairs get `LOCATION_NOT_SUPPORTED`.
- **`dev-weather` migrations:** 0018–0023 are not applied there (checked with `showmigrations` on
  26 November 2026). None of them are weather migrations, and F3 needs no migration. The test
  database applies all migrations before each run.
- **Home layout (not weather): needs re-verification after the `FarmerHeader` update.** Before
  PR #15, scrolled content passed under the status bar on iPhone; this has not been re-checked.
- **Supervisor decisions and questions:**
  - Decided: the `City - Region` location format; the field-work indicator replacing the
    recommendations, with the cold-weather (`frost`) factor included.
  - Open: `Used_In` with daily overwrites; buyers using the 1,045-city list.

## 11. Production

**Verified (read-only, Neon SQL Editor, 26 November 2026):** the `production` branch has the
`forecasting` migrations applied up to **0023**, so it already includes
`0017_weather_date_and_unique_location`. These were applied by the team outside this feature's
rollout steps. F3 and F4 need no new migration.

### Production

Each step needs explicit team and supervisor approval:

- Use a new production `SECRET_KEY` (the old hard-coded key remains in Git history).
- Set `ALLOWED_HOSTS` for the production host.

## 12. Development environment cleanup

Not a production step. Do it only when the team no longer needs the test resources.

- Delete the `test_neondb` test database on the `dev-weather` Neon branch. The automated
  database tests use it (section 9), so confirm with the team that no further test runs on
  `dev-weather` are planned.
- The `harvest-test` Neon branch (a copy of `production` used for the harvest recommendations,
  not for weather) is kept until the category pipeline integration testing is finished.
