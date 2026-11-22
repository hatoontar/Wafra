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
**Working branch:** `feature/weather`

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
| 5B | Django views, authentication, and URL routing | On hold (waiting for the accounts merge) |
| 5D | Registration validation and location update endpoint (accounts owner) | Pending 5B merge |
| 6 | React Native integration | Pending |
| 7 | End-to-end integration testing | Pending |
| 8 | Final technical and project documentation | Pending |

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
not be applied to production before Stage 8 and explicit team and
supervisor approval.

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

**Status: On hold --- do not start until prerequisites are met and
approval is given.**

Planned files:

-   `forecasting/weather_views.py`
-   `forecasting/urls.py` (`'weather'`, `'weather/locations'`; no
    trailing slashes)

Root URL configuration (`wafra_backend/urls.py`) --- the `/api/` prefix
lives only here:

    path('admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/', include('forecasting.urls')),

Routes and rate limits:

| Route | Access | Rate limit |
|---|---|---|
| `GET /api/weather` | Authenticated farmers only; location comes from the account, never from request parameters | `@endpoint('GET', scope='weather', limit=120)` |
| `GET /api/weather/locations` | Public (registration dropdowns) | `@endpoint('GET', scope='locations', limit=120)` |

Limits are per IP per 15 minutes. Each scope has its own counter, so
weather and locations requests never use the auth counter (`auth`, 100).

Planned integration:

-   Reuse the teammate's `account_from_request`, `@endpoint(method,
    scope, limit)`, and `ApiError`; no second authentication or
    rate-limit mechanism.
-   Inline role check in the view: buyer -> `FARMERS_ONLY` (403,
    «خدمة الطقس متاحة للمزارعين فقط.»).
-   Reuse the Stage 5A builders; compute "city data loaded" only when the
    result has no location.
-   View tests follow the accounts test style (`TestCase`, `cache.clear()`,
    tokens from `make_token`) and the `dev-weather` allowlist guard.

### Prerequisites

1.  Done: teammate's answers received and reviewed (branch
    `my-auth-backup`; diff touches only `accounts/`, `settings.py`,
    `urls.py`; `SECRET_KEY` set in `.env`; `scope`/`limit` and the
    `api/auth/` prefix implemented locally).
2.  Teammate creates her own Neon dev branch and points `.env` to it
    (her `.env` currently points to production).
3.  Teammate merges `main` into her branch, runs tests with `--keepdb` on
    her dev branch, pushes, and opens a pull request; it is merged into
    `main`.
4.  Update `feature/weather` from `main` and re-run all weather test
    suites.
5.  Explicit approval before starting Stage 5B.

## Stage 5D --- Registration validation and location updates

**Status: Pending (owner: accounts) --- after `feature/weather` is merged
into `main`.**

-   `POST /api/auth/register` validates region/city with
    `check_location` (farmers and buyers).
-   New `PATCH /api/auth/me/location` in `accounts`, validated the same
    way, so existing accounts with free-typed locations can fix them.
-   Accounts test data switched to real region/city pairs from the list.

## Stage 6 --- React Native integration

**Status: Pending Stage 5B completion and stable endpoint responses.**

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

## Stage 7 --- End-to-end integration testing

**Status: Pending Stage 6.**

Run on the Neon development database only:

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

## Stage 8 --- Final documentation and release

**Status: Pending Stage 7 and required supervisor approval.**

-   Document the final backend flow, endpoint contract, frontend
    behaviour, test results, and known limitations.
-   Update the SRS (section 5.2.4, cities CSV) and ERD (`weather_date`,
    unique `location`) only in line with approved project decisions.
-   Document selected-city coverage limitations and unsupported
    farmer-location behaviour.
-   Supervisor questions: the `City - Region` location format, `Used_In`
    with daily overwrites, buyers using the 1,045-city list.
-   Apply migration 0017 to production only after explicit team and
    supervisor approval (check `showmigrations` first: production should
    be at 0016).
-   Use a new `SECRET_KEY` in production (the old hardcoded key remains
    in Git history).
-   Delete the `test_neondb` test database on `dev-weather` when the
    branch is no longer needed.

## Code vs database: keep the two tracks separate

-   **Git/GitHub (code):** push, merge, and pull requests move code only.
    Migration files are code; merging them changes no database.
-   **Neon (database):** a database changes only when someone runs
    `migrate` (or tests) against the database in `DATABASE_URL`.
    Neon branches are database copies, unrelated to Git branches.
-   Nobody runs `migrate` against production until the approved Stage 8
    step.

## Working rules

-   Make changes on the agreed feature branch, not directly on `main`.
-   Keep weather retrieval logic in `forecasting/weather.py`; response
    construction in `forecasting/weather_responses.py`; location
    validation in `forecasting/location_validation.py`; HTTP handling in
    the planned view module.
-   Completed stages are not modified; new behaviour goes into new
    modules.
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
