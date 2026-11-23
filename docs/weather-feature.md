# Wafra Weather Feature — Technical Documentation

**Scope:** the weather feature as merged into `main` (last weather change: `1fdc4bf`, 23 November 2026).
It covers the backend (`backend/forecasting/`), the API contract, the recommendation rules, the
farmer app's weather card, and the test results. The development history is kept in
[`build-roadmap.md`](../build-roadmap.md).

---

## 1. Overview

- **What it does:** shows a farmer today's daily weather for the farm's registered city and
  region, plus up to three general (not crop-specific) agricultural recommendations.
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
  - Recommendations come from a rules file with documented evidence, limitations and sources.

## 2. Files

### Backend (`backend/forecasting/`)

| File | Role |
|---|---|
| `weather.py` | Cities CSV loading and lookup, Riyadh date, Open-Meteo request and validation, saving the `Weather` row, statuses |
| `weather_responses.py` | Pure response builders (`weather_body`, `weather_error`, `locations_body`, `locations_error`) and the `ErrorInfo` errors |
| `weather_views.py` | `weather_view` and `locations_view`: authentication, farmer check, rate limits, recommendations |
| `location_validation.py` | `check_location(*, region, city)` for exact region/city validation (used by `accounts`) |
| `weather_rules.json` | The four recommendation rules, with evidence, limitations and sources |
| `weather_rules.py` | Rules engine: validates the JSON, evaluates rules, never raises to the view |
| `urls.py` | Routes `weather` and `weather/locations` (included under `api/`) |
| `test_weather.py`, `test_weather_db.py`, `test_weather_responses.py`, `test_location_validation.py`, `test_weather_views.py`, `test_weather_rules.py` | Tests (section 9) |

Data file: `backend/data/reference/selected_cities_25_percent.csv` (supervisor-approved 25%
sample: 1,045 city-region pairs in 13 regions).

### Frontend (`frontend/src/`)

| File | Role |
|---|---|
| `services/weatherApi.ts` | `getWeather()` and the `useWeather()` hook (loading, refresh, errors, recommendations) |
| `components/farmer/WeatherCard.tsx` | The weather card, recommendations box and location-fix window |
| `app/(farmer)/fhome.tsx` | Farmer Home: places the card, pull-to-refresh, refresh pill, reload on focus, logout on `UNAUTHORIZED` |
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
  "recommendations": [
    { "id": "heat_extreme", "category": "heat", "message": "حرارة مرتفعة اليوم (40°م أو أكثر). راقب نباتاتك من الإجهاد الحراري، ويُفضَّل الري صباحًا أو مساءً بما يناسب محصولك ونظام الري." }
  ]
}
```

(Example values for a hot day. `status` is `current` or `outdated`; measurement values are not rounded.)

- **`recommendations`:**
  - `status` `current`: up to 3 items `{id, category, message}`, in priority order (section 6);
    an empty list when no rule applies.
  - `status` `outdated`: always `[]` (no advice for an old day).
  - If the rules file cannot be loaded, the error is logged and the list is `[]`; the weather
    is still returned.

**Errors:**

| HTTP | `code` | When | Source |
|---|---|---|---|
| 401 | `UNAUTHORIZED` | Missing or invalid token | accounts |
| 403 | `FARMERS_ONLY` | Logged in, not a farmer: «خدمة الطقس متاحة للمزارعين فقط.» | `weather_views.py` |
| 405 | `METHOD_NOT_ALLOWED` | Any method other than GET | accounts |
| 422 | `LOCATION_NOT_SUPPORTED` | The account's city-region pair is not in the cities data: «موقع مزرعتك غير مدعوم حاليًا في خدمة الطقس. يرجى التأكد من المدينة والمنطقة المسجلتين في حسابك.» | `weather_responses.py` |
| 429 | `TOO_MANY_REQUESTS` | Rate limit exceeded | accounts |
| 503 | `WEATHER_UNAVAILABLE` | No usable weather, or the cities data could not be loaded: «تعذر تحميل بيانات الطقس حاليًا. يرجى المحاولة لاحقًا.» | `weather_responses.py` |

Error responses never contain a `recommendations` key.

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

## 6. Recommendations

General, non-crop-specific advice derived from today's stored values. Rules live in
`weather_rules.json` (version 1, `max_recommendations: 3`). Each source is marked `primary`
(published by the issuing organization or authors) or `secondary` (press reporting of an
organization's guidance, used only as a supplementary source).

| Priority | `id` | `category` | Condition |
|---|---|---|---|
| 1 | `frost` | `cold` | `temperature_min` ≤ 0 °C |
| 2 | `heat_extreme` | `heat` | `temperature_max` ≥ 40 °C |
| 3 | `wind_spray` | `wind` | `wind_speed_kmh` > 16 km/h |
| 4 | `rain_irrigation` | `rain` | `precipitation_mm` ≥ 5 mm |

### 1. Frost (`frost`)

- **Condition:** `temperature_min` ≤ 0 °C
- **Message (`message_ar`, exact):**

  > تشير بيانات اليوم إلى احتمال صقيع (الصغرى صفر أو أقل). غطِّ النباتات الحساسة، وتابع تنبيهات المركز الوطني للأرصاد.

- **Evidence:** FAO defines frost as air temperature at or below 0 °C and lists passive protection methods. MEWA describes NCM agrometeorology as providing early warning of weather hazards affecting crops.
- **Limitations:** Uses today's daily minimum only. The minimum usually occurs around dawn, so the frost event may already have passed when the farmer opens the app. General awareness message, not crop-specific.
- **Sources:**
  - [FAO (2005) Frost Protection: fundamentals, practice and economics, Ch. 1](https://www.fao.org/4/y7223e/y7223e07.htm) (primary)
  - [FAO (2005) Frost Protection, passive protection methods](https://www.fao.org/4/y7223e/y7223e0e.htm) (primary)
  - [MEWA: role of agrometeorology (NCM) in reducing weather impacts on crops](https://www.mewa.gov.sa/ar/MediaCenter/News/Pages/News10722020.aspx) (primary)

### 2. Extreme heat (`heat_extreme`)

- **Condition:** `temperature_max` ≥ 40 °C
- **Message (`message_ar`, exact):**

  > حرارة مرتفعة اليوم (40°م أو أكثر). راقب نباتاتك من الإجهاد الحراري، ويُفضَّل الري صباحًا أو مساءً بما يناسب محصولك ونظام الري.

- **Evidence:** Research reports adverse effects on flowering and fruit set above 35 °C in tomato and reduced fruit set under heat in fruiting vegetables. MEWA agricultural extension (secondary press report) advised farmers in several regions to avoid irrigating during high heat and to irrigate in the early morning or evening; a MEWA primary page gives the same timing advice for trees in summer.
- **Limitations:** 40 °C is a proposed alert threshold for this app, not a universal crop-damage threshold. Evidence on flowering and fruit set comes mainly from fruiting crops such as tomato. The irrigation-timing advice is general guidance, not a universal instruction for all crops or irrigation systems: the MEWA primary source concerns trees, and extension research suggests timing matters less for drip irrigation.
- **Sources:**
  - [ICAR, Indian Journal of Agricultural Sciences: tomato under high temperature](https://epubs.icar.org.in/index.php/IJAgS/article/download/38052/17085/87674) (primary)
  - [Frontiers in Plant Science (2021): heat stress tolerance in tomato (review)](https://www.frontiersin.org/articles/10.3389/fpls.2021.786688/full) (primary)
  - [Sabq newspaper (1 July 2024): secondary report of MEWA agricultural extension weather advice to farmers](https://sabq.org/article/ojtRvmv) (secondary)
  - [MEWA: summer irrigation in early morning or late evening](https://www.mewa.gov.sa/en/MediaCenter/News/Pages/afforestation-environmental-sustainability-saudi.aspx) (primary)
  - [Penn State Extension: Does it matter what time of day you irrigate with drip irrigation?](https://extension.psu.edu/does-it-matter-what-time-of-day-you-irrigate-with-drip-irrigation) (primary)

### 3. Strong wind (spraying) (`wind_spray`)

- **Condition:** `wind_speed_kmh` > 16 km/h
- **Message (`message_ar`, exact):**

  > قد تشتد الرياح اليوم. تحقّق من سرعتها في المزرعة قبل رش المبيدات، وتجنّب الرش إذا تجاوزت نحو 16 كم/ساعة، والتزم بتعليمات ملصق المنتج.

- **Evidence:** Extension and regulatory guidance identifies wind above 10 mph (about 16 km/h) as a main cause of spray drift and advises against spraying above it. MEWA agricultural extension (secondary press report) advised farmers to avoid pest control during windy periods. Product labels may set their own limits.
- **Limitations:** The value is the daily maximum at 10 m, not the wind at spraying time or spray height. The message asks the farmer to check actual conditions; it does not prohibit spraying for the whole day.
- **Sources:**
  - [University of Kentucky: Pesticide drift (PSEP)](https://www.uky.edu/Ag/Entomology/PSEP/pdfs/65drift.pdf) (primary)
  - [Minnesota Department of Agriculture: herbicide drift management](https://www.mda.state.mn.us/sites/default/files/docs/2026-04/herbdriftmgmt_0.pdf) (primary)
  - [University of Minnesota Extension: Too windy to spray](https://extension.umn.edu/herbicides/too-windy-to-spray) (primary)
  - [Sabq newspaper (1 July 2024): secondary report of MEWA agricultural extension weather advice to farmers](https://sabq.org/article/ojtRvmv) (secondary)

### 4. Rain (review irrigation) (`rain_irrigation`)

- **Condition:** `precipitation_mm` ≥ 5 mm
- **Message (`message_ar`, exact):**

  > يُتوقع مطر اليوم (5 ملم أو أكثر). راجع جدول الري، فقد تحتاج إلى ري أقل بحسب كمية المطر الفعلية وحالة التربة.

- **Evidence:** FAO: irrigation need equals crop water need minus effective rainfall, and effectiveness depends on climate, soil and root depth. Several methods in FAO's effective-rainfall paper disregard daily rain below about 5-6 mm. Saudi reference evapotranspiration averages about 5 mm/day in January and over 15 mm/day in July.
- **Limitations:** ADAPTED threshold: 5 mm is taken from FAO-documented methods (mainly rice, outside Saudi Arabia). It is not a scientifically established universal threshold for Saudi farms. Reminder only: no automatic irrigation reduction is recommended.
- **Sources:**
  - [FAO Irrigation Water Management, Training Manual 3, Ch. 3: Effective rainfall](https://www.fao.org/4/s2022e/s2022e03.htm) (primary)
  - [FAO Irrigation Water Management, Training Manual 3: irrigation water need](https://www.fao.org/3/S2022E/s2022e08.htm) (primary)
  - [FAO Irrigation and Drainage Paper 25 (Dastane): Effective rainfall in irrigated agriculture](https://www.fao.org/3/X5560E/x5560e03.htm) (primary)
  - [KSU / ASABE (2010): Spatio-temporal variability of evapotranspiration over Saudi Arabia](https://wrc.ksu.edu.sa/sites/awc.ksu.edu.sa/files/imce_images/spatio-temporal_variability_of_evapotranspiration_0.pdf) (primary)

### How the engine works (`weather_rules.py`)

- **Matching:** a rule applies when all of its conditions hold. If a field a rule tests is
  missing or not a finite number, that rule is skipped.
- **Order and limit:** rules are sorted by `priority`; at most `max_recommendations` (3) are
  returned. Each item is `{id, category, message}`; `evidence`, `limitations` and `sources`
  never leave the backend.
- **Validation:** the whole file is rejected (`RulesError`) if anything is invalid, for example:
  - `version` is not the integer 1 (booleans and `1.0` are rejected);
  - `max_recommendations` is not a positive integer;
  - a rule misses a required key, or has an empty message, evidence or limitations text;
  - `field` is not one of the seven `Weather` measurement fields, or is not a string;
  - `operator` is not one of `>=`, `>`, `<=`, `<`, or is not a string;
  - `value` is not a finite number;
  - ids or priorities are duplicated, or a source has no title or URL.
- **Loading:** the file is read once per process after the first successful load. A failed
  load is logged and not cached, so the next request tries again.
- **Fail-safe:** `get_recommendations()` never raises; on any rules problem it returns `[]`.

### Considered but not adopted

| Candidate | Decision | Reason |
|---|---|---|
| Heat ≥ 35 °C (`heat_high`) | Dropped | Would trigger on most summer days in Saudi Arabia |
| Chilling, minimum < 10 °C | Deferred | Impact depends heavily on crop sensitivity |
| Hot and dry spraying (max > 25 °C and mean RH < 40%) | Dropped | Daily max/mean values do not match how the guidance is applied |
| Rain and spraying | Dropped | A daily total does not tell whether rain falls before or after spraying |
| Humidity / fungal disease | Not proposed | Guidance is based on hours above 90% RH; a daily mean cannot show that |
| Sunshine | Not proposed | No evidence-based general farmer action found |

## 7. Changing the rules safely

1. Work on a feature branch, never directly on `main`.
2. **Message wording only:** edit `message_ar`. Keep it consistent with the rule's `evidence` and
   `limitations` (for example, the frost message must not imply the frost is still coming).
3. **Thresholds, conditions or a new rule:** record the evidence, update `limitations` and
   `sources` (with `type`), and give the rule a unique `id` and `priority`. The allowed fields are
   the seven `Weather` fields listed in section 3.
4. Run:
   ```powershell
   python manage.py test forecasting.test_weather_rules forecasting.test_weather_views --keepdb
   ```
   `test_weather_rules.py` checks the shipped file and the thresholds of the four current rules,
   so a threshold change or a new rule also needs its tests updated.
5. A broken file does not break the weather screen (the list becomes `[]`), but it is logged as
   an error and must be fixed.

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
- `LOCATION_NOT_SUPPORTED` clears any previous weather and recommendations.

### Weather card states (`WeatherCard.tsx`)

| State | What the farmer sees |
|---|---|
| Loading (nothing loaded yet) | Spinner and «جاري تحميل الطقس...» |
| `current` | Location; average temperature (1 decimal) with a coloured thermometer; «متوسط الرطوبة», «أقصى رياح»; «أمطار اليوم» only when `precipitationMm` > 0; recommendations box |
| `current`, empty list | Recommendations box with «لا توجد توصيات خاصة بطقس اليوم.» |
| `outdated` | Weather values, no recommendations box, note «تعذر تحديث طقس اليوم. آخر تحديث: …» (date as e.g. «23 نوفمبر 2026») and «إعادة المحاولة» |
| Error, weather already shown | Weather stays visible, with the error note and «إعادة المحاولة» |
| Error, nothing loaded | Error message; «تعديل الموقع» for `LOCATION_NOT_SUPPORTED`, otherwise «إعادة المحاولة» (none for `UNAUTHORIZED`) |
| Always | `Weather data: Open-Meteo.com` |

- **Thermometer colour** (from `temperatureAvg`, limits in `TEMPERATURE_LIMITS`): below 15 °C blue;
  15–30 °C white; above 30 °C orange; 38 °C and above red; missing value white.
- **Recommendation icons** by `category`: `cold` snow, `heat` sun, `wind` flag, `rain` rain;
  any other category a leaf.
- **Location fix:** «تعديل الموقع» opens a window with the region and city pickers. «حفظ» calls
  `PATCH /api/auth/me/location`, then the weather reloads.

## 9. Testing

### Automated tests

| File | Tests | Database |
|---|---|---|
| `test_weather.py` | 73 | No |
| `test_weather_db.py` | 21 | Yes (`test_neondb` on `dev-weather`) |
| `test_weather_responses.py` | 35 | No |
| `test_location_validation.py` | 16 | No |
| `test_weather_views.py` | 29 | Yes |
| `test_weather_rules.py` | 41 | No |
| **Weather total** | **215** | |
| `accounts` tests (teammate) | 53 | Yes |

Two separate results are recorded:

- **Full suite at R3 (recommendations in the API): 268 tests passed** (215 weather + 53 accounts),
  `python manage.py test --keepdb`.
- **Recommendation tests after shortening the messages: 70 tests passed** (41 in
  `test_weather_rules.py` + 29 in `test_weather_views.py`). The full suite was not re-run for that
  change, which touched only `message_ar` values.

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

### Stage 7: end-to-end test on a phone (23 November 2026)

**Setup:** backend `runserver` on `dev-weather` (database `neondb`); app in Expo Go on an iPhone;
test farmer account. The account's old location was not supported; it was fixed in the app (T7)
to `الرياض - منطقة الرياض`.

| # | Test | Result |
|---|---|---|
| T1 | Real weather shown (24.3 °C average, 25% humidity, 7.4 km/h wind), white thermometer, no rain item, Open-Meteo attribution | Pass |
| T2 | Empty-day line «لا توجد توصيات خاصة بطقس اليوم.» on a day matching no rule | Pass |
| T3 | Pull-to-refresh: pill shown, exactly one `GET /api/weather` per pull | Pass |
| T4 | Stored values temporarily set to max 41 °C, wind 30 km/h, rain 8 mm: heat, wind and rain rows in that order with the approved text and icons; orange thermometer; «أمطار اليوم 8 مم» | Pass |
| T5 | Stored values temporarily set to min −1 °C: frost row only, blue thermometer | Pass |
| T6 | Restore: test row deleted; real weather fetched again; empty-day line back | Pass |
| T7 | Unsupported location: 422 message and «تعديل الموقع»; region and city saved; weather loaded | Pass |
| T8 | Backend stopped: Arabic network note with weather kept; after restart, «إعادة المحاولة» cleared it | Pass |
| — | `outdated` day on the phone | Not run (requires blocking Open-Meteo); covered by automated view tests |

T4–T6 edited only the test location's stored row on `dev-weather`, with team approval, and the
row was removed afterwards. T4 and T5 used the message wording before it was shortened; the
current wording is in section 6.

## 10. Known limitations and open items

- **Frost timing:** only today's daily minimum is used; it usually occurs around dawn, so the
  frost may already have passed when the farmer opens the app.
- **Today only:** `forecast_days=1`; no forecast for tomorrow.
- **Daily values:** wind is the daily maximum at 10 m and humidity the daily mean, not live
  readings.
- **No weather condition or code** is stored or returned.
- **City coverage:** the 1,045-pair sample; other pairs get `LOCATION_NOT_SUPPORTED`.
- **Migration 0018 has not been applied to `dev-weather`** (`0018_alter_produce_category`,
  checked with `showmigrations` on 23 November 2026). It belongs to the produce categories, not
  weather.
- **Home layout (not weather):** on iPhone, scrolled content passes under the status bar.
- **Supervisor questions:** the `City - Region` location format, `Used_In` with daily overwrites,
  buyers using the 1,045-city list, and the recommendations scope.

## 11. Production rollout (pending approval)

**Nothing in this section has been done.** Each step needs explicit team and supervisor approval.

- Check `showmigrations` on production first (expected: up to 0016).
- Apply migrations `0017_weather_date_and_unique_location` and `0018_alter_produce_category`.
  Verified from the migration files: 0017 depends on
  `0016_agreementtemplate_title_and_more`, and 0018 depends on
  `0017_weather_date_and_unique_location`, so they apply in that order. 0018 contains a single
  `AlterField` on `Produce.category` (choices: Vegetables, Fruits, Dates, Leafy Greens, Grains
  and Legumes, Fodder; `max_length=30`) and no data migration, so existing produce rows with
  other category values are not converted. Check those values before applying 0018.
- Use a new production `SECRET_KEY` (the old hard-coded key remains in Git history).
- Set `ALLOWED_HOSTS` for the production host.

## 12. Development environment cleanup

Not a production step. Do it only when the team no longer needs the test database.

- Delete the `test_neondb` test database on the `dev-weather` Neon branch. The automated
  database tests use it (section 9), so confirm with the team that no further test runs on
  `dev-weather` are planned.
