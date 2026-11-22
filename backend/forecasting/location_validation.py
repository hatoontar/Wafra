"""
Location validation for registration and location updates (Stage 5C).

check_location(region=..., city=...) tells whether a (region, city) pair is one of
the supported pairs listed by GET /api/weather/locations:

- the comparison is exact, character for character: no trimming, no whitespace
  or letter normalization, so stored values are always identical to list values;
- the pairs come from the same in-memory cities data as the locations endpoint
  (weather.get_regions_with_cities()), so "listed" and "valid" are the same set;
- every valid pair is also accepted by the Stage 4 weather lookup, which only
  additionally tolerates extra spaces;
- expected outcomes are returned, never raised; no database access.
"""
from . import weather


LOCATION_VALID = "valid"
LOCATION_INVALID = "invalid"
LOCATION_UNAVAILABLE = "unavailable"


def check_location(*, region, city):
    """Return LOCATION_VALID, LOCATION_INVALID or LOCATION_UNAVAILABLE.

    region, city: the values exactly as received. Keyword-only, so the two
    cannot be swapped by mistake. Any value that is not a string is invalid.
    LOCATION_UNAVAILABLE means the cities data could not be loaded, so a
    string pair cannot be checked.
    """
    if not isinstance(region, str) or not isinstance(city, str):
        return LOCATION_INVALID

    regions_with_cities = weather.get_regions_with_cities()
    if regions_with_cities is None:
        return LOCATION_UNAVAILABLE

    if city in regions_with_cities.get(region, ()):
        return LOCATION_VALID
    return LOCATION_INVALID
