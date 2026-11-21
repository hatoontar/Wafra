# Wafra Weather Feature --- Build Roadmap

**Purpose:** Internal development record for the Wafra weather feature.
It tracks stages, technical decisions, tests, commits, dependencies, and
remaining work. It complements the SRS and ERD; it does not replace
formal project documentation.

**Repository:** `Wafra`\
**Backend:** Django / Python\
**Frontend:** React Native / TypeScript\
**Database:** PostgreSQL (Neon)\
**Weather provider:** Open-Meteo\
**Working branch:** `feature/weather`

## Progress overview

  -----------------------------------------------------------------------
  Stage                   Scope                   Status
  ----------------------- ----------------------- -----------------------
  0                       Preparation and         Completed
                          development setup       

  1                       Inspect existing code,  Completed
                          data, and database      

  2                       CSV lookup, Open-Meteo  Completed
                          retrieval, and Riyadh   
                          date helper             

  3                       Weather database design Completed
                          and migration           

  4                       Weather retrieval logic Completed
                          and database behaviour  

  5A                      Pure API response       Completed
                          builders                

  5B                      Django views,           On hold
                          authentication, and URL 
                          routing                 

  6                       React Native            Pending
                          integration             

  7                       End-to-end integration  Pending
                          testing                 

  8                       Final technical and     Pending
                          project documentation   
  -----------------------------------------------------------------------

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

-   CSV: `backend/data/reference/selected_cities_25_percent.csv`.
-   Contains **1,045 city-region combinations** across **13 regions**.
-   Loaded into memory at application startup.
-   Farmer location is resolved using `Farmer.City` and `Farmer.Region`;
    no separate City model or city IDs.
-   Lookup uses a normalized city-region key.
-   Standard database location string: `City - Region`.
-   Unsupported pairs are not assigned guessed coordinates.

### 2B. Open-Meteo daily weather retrieval

The implementation uses Open-Meteo's Forecast API and these daily
variables:

  Open-Meteo variable           Stored meaning
  ----------------------------- ---------------------------------
  `temperature_2m_mean`         Average temperature
  `temperature_2m_max`          Maximum temperature
  `temperature_2m_min`          Minimum temperature
  `relative_humidity_2m_mean`   Average relative humidity
  `wind_speed_10m_max`          Maximum wind speed in km/h
  `precipitation_sum`           Precipitation in mm
  `sunshine_duration`           Converted from seconds to hours

-   The request uses the Riyadh timezone and km/h wind units.
-   The existing Arabic weather-condition mapping was reviewed, but the
    final API/database contract does **not** store or return a weather
    condition or weather code.
-   Expected API failures and invalid responses are handled by the
    weather retrieval code.

### 2C. Riyadh date handling

-   Weather dates are evaluated using the `Asia/Riyadh` timezone.
-   Django timezone support is enabled; the weather record uses the
    Riyadh-local date.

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

The development migration was applied and verified on the Neon
development database. Main-database changes remain subject to team and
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
    row and set its weather date.
6.  If fetching or saving fails, preserve an existing record and return
    it as outdated; if no record exists, return unavailable.
7.  Use the Riyadh-local date consistently.

**Tests completed:** - 73 database-free tests in
`forecasting/test_weather.py`. - 21 PostgreSQL tests in
`forecasting/test_weather_db.py`, run with `--keepdb` against
`test_neondb`. - Stage 4 total: **94 tests**.

## Stage 5A --- API response builders

**Status: Completed and pushed**

Files added: - `forecasting/weather_responses.py` -
`forecasting/test_weather_responses.py`

The response module is intentionally independent of Django request
handling, accounts, `ApiError`, and database access. It converts Stage 4
results into the agreed API response structures.

### Weather success response

-   Wrapped in `{"weather": {...}}`.
-   Uses camelCase response keys.
-   Includes `status`, `location`, `weatherDate` (ISO date), `source`
    (`Open-Meteo`), and the seven measurements.
-   Measurement values are not rounded by the response builder.
-   Does not include a condition, weather code, or `updatedAt`.

### Error responses

  -----------------------------------------------------------------------------
  Error code                                  HTTP status Meaning
  -------------------------- ---------------------------- ---------------------
  `WEATHER_UNAVAILABLE`                               503 Weather could not be
                                                          retrieved or city
                                                          data could not be
                                                          loaded

  `LOCATION_NOT_SUPPORTED`                            422 The farmer's
                                                          city-region pair is
                                                          not supported by the
                                                          selected cities data

  `LOCATIONS_UNAVAILABLE`                             503 The regions/cities
                                                          list could not be
                                                          loaded
  -----------------------------------------------------------------------------

The farmer-only authorization error belongs in the Stage 5B view layer,
not in this pure response module.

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
-   `python manage.py test forecasting.test_weather_responses -v 2`: 35
    tests passed.
-   `python manage.py test forecasting.test_weather`: 73 tests passed.
-   Stage 5A response-builder tests did not require or access the
    database.

### Git record

-   Branch: `feature/weather`
-   Commit: `8c58a8a`
-   Commit message: `Add weather API response builders (Stage 5A)`
-   Push: successful to `origin/feature/weather`
-   Working tree after push: clean

**Current test count across the weather work: 129 tests** - 73 Stage 4
database-free tests - 35 Stage 5A database-free tests - 21 PostgreSQL
tests

## Stage 5B --- Django API views and routing

**Status: On hold --- do not start until prerequisites are met and
approval is given.**

Planned files: - `forecasting/weather_views.py` -
`forecasting/urls.py` - Include forecasting URLs from the root project
URL configuration.

Planned routes: - `GET /weather` --- authenticated farmers only;
location comes from the logged-in farmer's account, never request
parameters. - `GET /weather/locations` --- public regions/cities list
for registration dropdowns.

Planned integration: - Reuse the teammate's `account_from_request`,
`@endpoint('GET')`, and `ApiError` mechanisms. - Return `FARMERS_ONLY`
(403) for a buyer attempting to access `/weather`. - Reuse Stage 5A
response builders for success and weather/location errors. - Agree with
the authentication owner on rate-limit scope for the public locations
endpoint before implementation.

### Prerequisites

1.  Receive and review the teammate's answers to the seven integration
    questions, especially:
    -   exact branch name and
        `git diff --stat main...<branch> -- backend/` output (three-dot
        diff);
    -   which database her branch/environment uses and read-only
        migration status;
    -   whether `.env` defines `SECRET_KEY` (yes/no only; never share
        the secret).
2.  Ensure the teammate's `accounts` app reaches the shared base and her
    branch is brought up to date appropriately.
3.  Update `feature/weather` from the agreed shared base and review the
    resulting changes.
4.  Obtain explicit approval before starting Stage 5B.

Do not create a duplicate authentication mechanism, guess integration
details, or run migrations against the main database as part of this
stage.

## Stage 6 --- React Native integration

**Status: Pending Stage 5B completion and stable endpoint responses.**

-   Connect the weather screen through the existing API client.
-   Display loading, `current`, `outdated`, and `unavailable` states.
-   For outdated data, show the date represented by `weatherDate`.
-   Show the Open-Meteo attribution: `Weather data: Open-Meteo.com`.
-   Integrate the regions/cities list into farmer registration so
    submitted city-region values match the selected CSV data.
-   Keep weather functionality farmer-only; buyers do not receive the
    weather UI.

## Stage 7 --- End-to-end integration testing

**Status: Pending Stage 6.**

Run on the Neon development database:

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

Use server-side logs to verify Open-Meteo call counts and locations.

## Stage 8 --- Final documentation and release

**Status: Pending Stage 7 and required supervisor approval.**

-   Document the final backend flow, endpoint contract, frontend
    behaviour, test results, and known limitations.
-   Update the SRS and ERD only in line with approved project decisions.
-   Document selected-city coverage limitations and unsupported
    farmer-location behaviour.
-   Apply production/main-database changes only after required team and
    supervisor approval.

## Working rules

-   Make changes on the agreed feature branch, not directly on `main`.
-   Keep weather retrieval logic in `forecasting/weather.py`; response
    construction in `forecasting/weather_responses.py`; HTTP handling in
    the planned view module.
-   Do not add a City entity or city IDs for this feature.
-   Do not add a weather condition/code or fetch timestamp unless the
    team and supervisor explicitly revise the approved design.
-   Do not introduce scheduled weather jobs; retrieval is on demand.
-   Use the Neon development database for database integration tests.
-   Do not expose credentials, `SECRET_KEY`, or full database connection
    strings in shared logs or documentation.
-   Update this roadmap when a stage is completed, including test
    results and commit reference.
