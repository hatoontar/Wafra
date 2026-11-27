# Wafra Weather Feature --- Build Roadmap

**Purpose:** Internal development record for the Wafra weather feature.
It tracks stages, technical decisions, tests, commits, dependencies, and
remaining work. It complements the SRS and ERD; it does not replace
formal project documentation.

**Repository:** `Wafra`\
**Backend:** Django / Python\
**Frontend:** React Native / TypeScript (Expo Go on phones)\
**Database:** PostgreSQL (Neon)\
**Weather provider:** Open-Meteo\
**Status:** merged into `main` (last weather change: PR #13, merged as `c1122c2` on 26 November 2026)\
**Technical reference:** [`docs/weather-feature.md`](docs/weather-feature.md)

## Progress overview

| Stage | Scope | Status |
|---|---|---|
| 0 | Preparation and development setup | Completed |
| 1 | Inspect existing code, data, and database | Completed |
| 2 | CSV lookup, Open-Meteo retrieval, and Riyadh date helper | Completed |
| 3 | Weather database design and migration | Completed |
| 4 | Weather retrieval logic and database behaviour | Completed |
| 5A | Pure API response builders | Completed |
| 5C | Location validation function (`check_location`) | Completed |
| 5B | Django views, authentication, and URL routing | Completed |
| 5D | Registration validation and location update endpoint (accounts owner) | Completed |
| 6 | React Native integration | Completed |
| R0--R4 | Weather recommendations (rules, engine, API, weather card) | Completed; replaced by F3 |
| 7 | End-to-end integration testing | Completed |
| 8 | Final technical and project documentation (R5) | Technical documentation completed; updated in F5 |
| F0--F2 | Field-work indicator: scope, thresholds and design | Completed |
| F3 | Field-work indicator backend | Completed and merged |
| F4 | Weather card field-work box (Norah) | Completed and merged |
| F5 | Documentation update | Technical documentation updated; SRS update postponed |
| --- | Production | Migrations at 0023 (verified); `SECRET_KEY` and `ALLOWED_HOSTS` pending approval |

## Stage 0 --- Preparation

**Status: Completed**

-   Collected and reviewed relevant backend, frontend, data, and project
    documents.
-   Set up the `feature/weather` Git branch for weather development.
-   Used a separate Neon development database branch (`dev-weather`) for
    weather database work and testing.
-   Prepared the selected Saudi cities CSV and local Python environment.
-   Kept database credentials and secrets out of shared documentation.

## Stage 1 --- Inspect existing code and data

**Status: Completed**

-   Reviewed the Django project structure, weather-related code, models,
    migrations, and settings.
-   Reviewed the Farmer city and region fields and selected city data.
-   Compared existing forecasting files and migration history before
    integrating weather work.
-   Confirmed development should build on the current shared project
    base, not older local copies.
-   Identified authentication and routing as dependencies for exposing
    weather through API endpoints.

## Stage 2 --- Database-independent weather building blocks

**Status: Completed**

### 2A. City CSV loading and lookup

-   CSV: `backend/data/reference/selected_cities_25_percent.csv`
    (supervisor-approved 25% sample).
-   Contains **1,045 city-region combinations** across **13 regions**.
-   Loaded into memory once at application startup (`AppConfig.ready()`).
-   Farmer location is resolved using `Farmer.city` and `Farmer.region`;
    no separate City model or city IDs.
-   The weather lookup uses a whitespace-normalized city-region key (no
    merging of Arabic letter variants).
-   Standard database location string: `City - Region`.
-   Unsupported pairs are not assigned guessed coordinates.

### 2B. Open-Meteo daily weather retrieval

The implementation uses Open-Meteo's Forecast API (`forecast_days=1`,
10-second timeout) and these daily variables:

| Open-Meteo variable | Stored meaning |
|---|---|
| `temperature_2m_mean` | Average temperature |
| `temperature_2m_max` | Maximum temperature |
| `temperature_2m_min` | Minimum temperature |
| `relative_humidity_2m_mean` | Average relative humidity |
| `wind_speed_10m_max` | Maximum wind speed in km/h |
| `precipitation_sum` | Precipitation in mm |
| `sunshine_duration` | Converted from seconds to hours |

-   The request uses the Riyadh timezone and km/h wind units.
-   The response must be for today's Riyadh date; otherwise it is
    rejected and nothing is saved.
-   The existing Arabic weather-condition mapping was reviewed, but the
    final API/database contract does **not** store or return a weather
    condition or weather code.
-   Expected API failures and invalid responses are handled by the
    weather retrieval code.

### 2C. Riyadh date handling

-   Weather dates are evaluated using the `Asia/Riyadh` timezone.
-   Django timezone support is enabled (`TIME_ZONE` stays `UTC`); the
    weather record uses the Riyadh-local date.

## Stage 3 --- Weather database design

**Status: Completed**

Final implementation decisions:

-   Reuse the existing `Weather` entity.
-   `Weather.location` is unique and stores the `City - Region`
    combination.
-   Maintain one row per city-region location and update it in place.
-   `Weather.weather_date` stores the date represented by the daily
    weather data.
-   Do not add a separate City entity or city IDs.
-   Do not add `WeatherCode`, `WeatherCondition`, `fetchedAt`, or
    `updatedAt` fields for this feature.
-   Retrieve weather on demand when a farmer opens the weather page; no
    scheduled job.
-   Fetch weather only for the requesting farmer's city-region.

Migration `0017_weather_date_and_unique_location` was applied and
verified on the Neon development database (`dev-weather`) only. It must
not be applied to production before the production rollout and explicit
team and supervisor approval.

*The instruction above applied at the time Stage 3 was completed.*

*Update (26 November 2026):* `production` is now at migration 0023,
which includes 0017; see [Production](#production).

## Stage 4 --- Weather retrieval logic

**Status: Completed**

Implementation: `forecasting/weather.py`.

1.  Read the farmer's city and region.
2.  Resolve the pair through the in-memory CSV lookup.
3.  If a stored record is dated today or later, return it without
    calling Open-Meteo.
4.  If the record is missing or outdated, request daily weather for that
    location.
5.  On successful fetch and save, create or update the existing location
    row and set its weather date (a newer stored date is never
    overwritten; unique-constraint conflicts are identified by
    constraint name; one retry after a `weather_id` conflict).
6.  If fetching or saving fails, preserve an existing record and return
    it as outdated; if no record exists, return unavailable.
7.  Use the Riyadh-local date consistently.

**Tests completed:**

-   73 database-free tests in `forecasting/test_weather.py`.
-   21 PostgreSQL tests in `forecasting/test_weather_db.py`, run with
    `--keepdb` against `test_neondb` on `dev-weather` (a host allowlist
    guard stops the run on any other database).
-   Stage 4 total: **94 tests**.

## Stage 5A --- API response builders

**Status: Completed and pushed**

Files added:

-   `forecasting/weather_responses.py`
-   `forecasting/test_weather_responses.py`

The response module is intentionally independent of Django request
handling, accounts, `ApiError`, and database access. It converts Stage 4
results into the agreed API response structures. Errors are described as
`ErrorInfo(status, code, message)`, so the view can raise
`ApiError(*error)`.

### Weather success response

-   Wrapped in `{"weather": {...}}`.
-   Uses camelCase response keys.
-   Includes `status`, `location`, `weatherDate` (ISO date), `source`
    (`Open-Meteo`), and the seven measurements.
-   Measurement values are not rounded by the response builder.
-   Does not include a condition, weather code, or `updatedAt`.

### Error responses

| Error code | HTTP status | Meaning |
|---|---|---|
| `WEATHER_UNAVAILABLE` | 503 | Weather could not be retrieved, or city data could not be loaded |
| `LOCATION_NOT_SUPPORTED` | 422 | The farmer's city-region pair is not supported by the selected cities data |
| `LOCATIONS_UNAVAILABLE` | 503 | The regions/cities list could not be loaded |

The farmer-only authorization error (`FARMERS_ONLY`, 403) belongs in the
Stage 5B view layer, not in this pure response module.

### Locations response

-   Wrapped as `{"regions": [...]}`.
-   Each region contains its name and list of cities.
-   Regions and cities are sorted alphabetically.
-   Arabic hamza variants are normalized for sorting only; original
    display names are preserved.

### Stage 5A tests and verification

-   35 database-free tests in `forecasting/test_weather_responses.py`.
-   Tests cover response keys and values, errors, sorting, CSV contents,
    and module independence.
-   Verified all **1,045** selected city-region pairs resolve through
    the lookup.
-   `python manage.py check` completed without issues.
-   Stage 5A tests did not require or access the database.

**Git record:** `8c58a8a` --- `Add weather API response builders (Stage 5A)`

## Stage 5C --- Location validation function

**Status: Completed and pushed**

Files added:

-   `forecasting/location_validation.py`
-   `forecasting/test_location_validation.py`

`check_location(*, region, city)` returns one of three constants:
`LOCATION_VALID`, `LOCATION_INVALID`, or `LOCATION_UNAVAILABLE`.

-   Exact, character-for-character match against the pairs listed by
    `GET /api/weather/locations` (same in-memory data); no trimming or
    normalization, so stored values always equal list values.
-   Every valid pair is also accepted by the Stage 4 weather lookup.
-   Keyword-only arguments, so region and city cannot be swapped.
-   Non-string input is invalid; unloaded city data gives
    `LOCATION_UNAVAILABLE`.
-   Used later (Stage 5D) by the accounts owner for registration and
    location updates, for **both farmers and buyers**: invalid pair ->
    `400 VALIDATION`; list unavailable -> `503 LOCATIONS_UNAVAILABLE`
    (reusing the Stage 5A `ErrorInfo`).

**Tests:** 16 database-free tests (all 1,045 pairs valid, wrong region,
swapped values, extra spaces, letter variants, unavailable data, module
independence).

**Git record:** `44f4915` --- `Add check_location for exact region/city validation (Stage 5C)`

**Current test count across the weather work: 145 tests**

-   73 Stage 4 database-free tests
-   35 Stage 5A database-free tests
-   16 Stage 5C database-free tests
-   21 PostgreSQL tests

## Stage 5B --- Django API views and routing

**Status: Completed**

- Implemented `GET /api/weather` (farmers only).
- Implemented `GET /api/weather/locations` (public endpoint).
- Integrated the endpoints with the Accounts authentication utilities.
- Added separate rate limits for weather and locations (120 requests per 15 minutes per IP).
- Added 25 endpoint tests.

**Commit:** `d61f5b6`

**Verification:**
- 198 tests passed across Weather and Accounts.
- Django system check: passed.
- `makemigrations --check --dry-run`: no changes detected.
- Tested against `dev-weather`.
- Production database was not accessed.

### Integration History

- Merged Accounts into `feature/weather`: `8965ddd`.
- Completed and pushed Stage 5B: `d61f5b6`.

## Stage 5D --- Registration validation and location updates

**Status: Completed (owner: accounts).** Commit `e4ce07f`.

-   `POST /api/auth/register` validates region/city with
    `check_location` (farmers and buyers).
-   New `PATCH /api/auth/me/location` in `accounts`, validated the same
    way, so existing accounts with free-typed locations can fix them.
-   Accounts test data switched to real region/city pairs from the list.

## Stage 6 --- React Native integration

**Status: Completed.** Region/city pickers from `GET /api/weather/locations`
(`6712e5f`); weather card on farmer Home (PR #5, merged as `f736125`).
Final behaviour: [`docs/weather-feature.md`](docs/weather-feature.md),
section 8. The original plan is kept below.

-   App base URL ends with `/api`; request timeout 15 seconds (longer
    than the backend's 10-second Open-Meteo timeout).
-   Connect the weather screen through the existing API client.
-   Display loading, `current`, `outdated`, and error states
    (`LOCATION_NOT_SUPPORTED`, `WEATHER_UNAVAILABLE`), with retry on 503.
-   For outdated data, show the date represented by `weatherDate`.
-   Show the Open-Meteo attribution: `Weather data: Open-Meteo.com`.
-   Registration (farmers and buyers) uses the regions/cities list:
    region first, then that region's cities; values saved exactly as
    received.
-   Offer a way to update the location for `LOCATION_NOT_SUPPORTED`.
-   Keep weather functionality farmer-only; buyers do not receive the
    weather UI.
-   Phones only (Expo Go); no web build, so no CORS configuration.

## Recommendations (R0--R4)

**Status: Completed; replaced by the field-work indicator (F3).**
General, non-crop-specific recommendations added to `GET /api/weather`
as a sibling `recommendations` list. The list and its rules were removed
in F3; this section is kept as history.

-   R0--R1: scope decisions and research; four rules approved (frost,
    extreme heat, strong wind, rain), each with evidence, limitations
    and sources. Rejected and deferred candidates are listed in the
    technical documentation.
-   R2: `weather_rules.json` and `weather_rules.py` with 41 tests
    (`2306f7f`).
-   R3: recommendations in the weather view; current weather only,
    empty list when outdated; 4 new view tests (`c16ca9c`). PR #6,
    merged as `081e191`. Full suite: **268 tests passed**.
-   R4: weather card shows the list, an empty-day line, and no box on
    outdated days (PR #8, merged as `67ccb31`).
-   Shorter Arabic messages: only `message_ar` changed (`4369205`, on
    `main` as `1fdc4bf`). **70 recommendation tests passed** (41 engine
    + 29 view).

## Field-work indicator (F0--F5)

**Status: Completed and merged into `main` (26 November 2026).**
Replaces the R0--R4 recommendations with a daily field-work suitability
indicator on the farmer Home screen. Details:
[`docs/weather-feature.md`](docs/weather-feature.md), section 6.

-   F0--F2: decisions and design.
    -   The supervisor approved replacing the recommendations with the
        indicator, with four factors: heat, rain, wind and frost (frost
        was added as the fourth factor and confirmed by the supervisor).
    -   Thresholds, all adapted from sources written for other purposes:
        `temperature_max` ≥ 35 °C, `precipitation_mm` ≥ 5 mm,
        `wind_speed_kmh` ≥ 50 km/h, `temperature_min` ≤ 0 °C.
    -   Three statuses: `suitable`, `not_suitable`, `unknown`; missing
        data is never shown as suitable.
    -   Separate advice for each factor; the heat advice concerns the
        peak heat hours, not the whole day.
-   F3 (backend): `weather_rules.json` version 2, `get_field_work()` in
    `weather_rules.py`, and `fieldWork` in `GET /api/weather` instead of
    `recommendations` (`null` when the weather is outdated or the rules
    cannot be loaded). Commit `62d17eb`; shorter Arabic texts in
    `dae3995`. **87 field-work tests passed** (58 rules + 29 view).
-   F4 (frontend, Norah): `weatherApi.ts` and `WeatherCard.tsx` read
    `fieldWork`; the box shows «توصيات العمل الميداني», the status label
    and the message, and is hidden when `fieldWork` is `null` or the
    weather is not current. Commit `3074ab9`, part of PR #15.
-   Joint test (26 November 2026): a local branch combining F3 and
    PR #15 merged without conflicts; full suite **298 tests passed**; on
    an iPhone, suitable, heat, wind and rain, cold and the connection
    error all showed correctly, and the test row was restored.
-   Merges: PR #15 into `main` as `ed6cbe2`, then PR #13 (F3) as
    `c1122c2`.
-   F5: technical documentation updated. The SRS update is postponed.

## Stage 7 --- End-to-end integration testing

**Status: Completed (23 November 2026), before F3.** Run on `dev-weather` with
the app on an iPhone (Expo Go). Tests T1--T8 passed: real weather,
empty-day line, pull-to-refresh, recommendation rows (heat, wind and
rain; frost), restore, unsupported-location fix, and network error with
retry. The `outdated` state was not run on the phone; it is covered by
automated tests. Results: [`docs/weather-feature.md`](docs/weather-feature.md),
section 9.

The original plan is kept below. Run on the Neon development database only:

1.  A farmer with a supported location opens weather and a record is
    created.
2.  The same farmer opens weather again and no unnecessary Open-Meteo
    request occurs.
3.  A second farmer in the same city uses the same location record.
4.  An outdated record is refreshed in place.
5.  A fetch failure preserves existing data and its date.
6.  A failure with no existing record returns unavailable and creates no
    row.
7.  A buyer is denied access to the weather endpoint.
8.  Concurrent requests do not create duplicate location rows.
9.  Date handling remains correct around midnight in Riyadh.

Open-Meteo call counts are already proven by the automated tests.
Console logs of each call would need a `LOGGING` settings change, which
requires explicit approval.

## Stage 8 --- Final documentation (R5)

**Status: Technical documentation completed; updated in F5 for the
field-work indicator. SRS update postponed; ERD updates still pending
supervisor approval.**

-   Technical documentation: [`docs/weather-feature.md`](docs/weather-feature.md)
    (backend flow, API contract, recommendation rules, app behaviour,
    tests, limitations).
-   Update the SRS (section 5.2.4, cities CSV) and ERD (`weather_date`,
    unique `location`) only in line with approved project decisions.
-   Supervisor decisions since R5: the `City - Region` location format
    was approved, and the recommendations were replaced by the
    field-work indicator. Still open: `Used_In` with daily overwrites,
    and buyers using the 1,045-city list.

## Production

**Verified (read-only, Neon SQL Editor, 26 November 2026):** the
`production` branch has the `forecasting` migrations applied up to
**0023**, which includes `0017_weather_date_and_unique_location`. They
were applied by the team outside this feature's rollout steps. F3 and F4
need no new migration.

Each remaining step needs explicit team and supervisor approval:

-   Use a new `SECRET_KEY` in production (the old hardcoded key remains
    in Git history).
-   Set `ALLOWED_HOSTS` for the production host.

`dev-weather` is at 0017: migrations 0018--0023 are not applied there
(checked with `showmigrations` on 26 November 2026). None of them are
weather migrations.

## Development Environment Cleanup

**Status: Pending (not a production step).**

-   Delete the `test_neondb` test database on `dev-weather` when the
    team no longer needs it.
-   The `harvest-test` Neon branch (a copy of `production` for the
    harvest recommendations, not for weather) is kept until the
    category pipeline integration testing is finished.

## Code vs database: keep the two tracks separate

-   **Git/GitHub (code):** push, merge, and pull requests move code only.
    Migration files are code; merging them changes no database.
-   **Neon (database):** a database changes only when someone runs
    `migrate` (or tests) against the database in `DATABASE_URL`.
    Neon branches are database copies, unrelated to Git branches.
-   Nobody runs `migrate` against production until the approved
    production rollout.

## Working rules

-   Make changes on the agreed feature branch, not directly on `main`.
-   Keep weather retrieval logic in `forecasting/weather.py`; response
    construction in `forecasting/weather_responses.py`; location
    validation in `forecasting/location_validation.py`; HTTP handling in
    `forecasting/weather_views.py`; field-work rules in
    `forecasting/weather_rules.json` and `forecasting/weather_rules.py`.
-   Completed implementation stages are not reopened for new
    behaviour. Subsequent decisions and status changes are recorded as
    dated updates without rewriting the historical record.
-   Do not add a City entity or city IDs for this feature.
-   Do not add a weather condition/code or fetch timestamp unless the
    team and supervisor explicitly revise the approved design.
-   Do not introduce scheduled weather jobs; retrieval is on demand.
-   Use the Neon development database for database integration tests;
    run them by label with `--keepdb`.
-   Do not expose credentials, `SECRET_KEY`, or full database connection
    strings in shared logs or documentation.
-   Update this roadmap when a stage is completed, including test
    results and commit reference.
