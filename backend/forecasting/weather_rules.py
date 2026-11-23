"""Weather recommendations: general (not crop-specific) advice for today's weather.

The rules are stored in weather_rules.json, next to this file. This module only
reads them and checks them against one day's weather values. It never fetches
weather and never touches the database.
"""
import json
import logging
import math
import operator
import threading
from pathlib import Path

from .weather import DAILY_VARIABLES_TO_FIELDS

logger = logging.getLogger(__name__)

RULES_PATH = Path(__file__).with_name("weather_rules.json")
SUPPORTED_RULES_VERSION = 1

# A rule may only test the stored Weather measurement fields.
RULE_FIELDS = frozenset(DAILY_VARIABLES_TO_FIELDS.values())

OPERATORS = {
    ">=": operator.ge,
    ">": operator.gt,
    "<=": operator.le,
    "<": operator.lt,
}

REQUIRED_RULE_KEYS = (
    "id", "category", "priority", "conditions",
    "message_ar", "evidence", "limitations", "sources",
)


class RulesError(ValueError):
    """The rules file is missing, unreadable, or invalid."""


def _is_number(value):
    """True for real int/float values that are not NaN or infinity (booleans excluded)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _is_text(value):
    return isinstance(value, str) and value.strip() != ""


def _validate_condition(rule_id, condition):
    if not isinstance(condition, dict):
        raise RulesError(f"rule {rule_id!r}: each condition must be an object")
    field = condition.get("field")
    op = condition.get("operator")
    value = condition.get("value")
    if not isinstance(field, str) or field not in RULE_FIELDS:
        raise RulesError(f"rule {rule_id!r}: unknown field {field!r}")
    if not isinstance(op, str) or op not in OPERATORS:
        raise RulesError(f"rule {rule_id!r}: unknown operator {op!r}")
    if not _is_number(value):
        raise RulesError(f"rule {rule_id!r}: value must be a number, got {value!r}")
    return (field, op, value)


def _validate_rule(rule):
    if not isinstance(rule, dict):
        raise RulesError("each rule must be an object")
    missing = [key for key in REQUIRED_RULE_KEYS if key not in rule]
    if missing:
        raise RulesError(f"rule {rule.get('id')!r}: missing keys {missing}")

    rule_id = rule["id"]
    if not _is_text(rule_id):
        raise RulesError(f"invalid rule id: {rule_id!r}")
    for key in ("category", "message_ar", "evidence", "limitations"):
        if not _is_text(rule[key]):
            raise RulesError(f"rule {rule_id!r}: {key} must be non-empty text")
    priority = rule["priority"]
    if isinstance(priority, bool) or not isinstance(priority, int):
        raise RulesError(f"rule {rule_id!r}: priority must be an integer")

    conditions = rule["conditions"]
    if not isinstance(conditions, list) or not conditions:
        raise RulesError(f"rule {rule_id!r}: conditions must be a non-empty list")

    sources = rule["sources"]
    if not isinstance(sources, list) or not sources:
        raise RulesError(f"rule {rule_id!r}: sources must be a non-empty list")
    for source in sources:
        if not (isinstance(source, dict) and _is_text(source.get("title"))
                and _is_text(source.get("url"))):
            raise RulesError(f"rule {rule_id!r}: each source needs a title and a url")

    return {
        "id": rule_id,
        "category": rule["category"],
        "priority": priority,
        "conditions": tuple(_validate_condition(rule_id, c) for c in conditions),
        "message": rule["message_ar"],
    }


def validate_rules(data):
    """Check the decoded JSON and return the rules ready for use.

    Returns {"max_recommendations": int, "rules": [rule, ...]} with the rules
    sorted by priority. Raises RulesError on any problem; nothing partial is kept.
    """
    if not isinstance(data, dict):
        raise RulesError("the rules file must contain a JSON object")
    version = data.get("version")
    if (isinstance(version, bool) or not isinstance(version, int)
            or version != SUPPORTED_RULES_VERSION):
        raise RulesError(f"unsupported rules version: {version!r}")

    max_recommendations = data.get("max_recommendations")
    if (isinstance(max_recommendations, bool) or not isinstance(max_recommendations, int)
            or max_recommendations < 1):
        raise RulesError("max_recommendations must be a positive integer")

    raw_rules = data.get("rules")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise RulesError("rules must be a non-empty list")

    rules = [_validate_rule(rule) for rule in raw_rules]

    ids = [rule["id"] for rule in rules]
    if len(set(ids)) != len(ids):
        raise RulesError("rule ids must be unique")
    priorities = [rule["priority"] for rule in rules]
    if len(set(priorities)) != len(priorities):
        raise RulesError("rule priorities must be unique")

    rules.sort(key=lambda rule: rule["priority"])
    return {"max_recommendations": max_recommendations, "rules": rules}


def load_rules(path=RULES_PATH):
    """Read and validate the rules file. Raises RulesError on any problem."""
    try:
        with open(path, encoding="utf-8") as rules_file:
            data = json.load(rules_file)
    except (OSError, ValueError) as error:
        raise RulesError(f"cannot read {path}: {error}")
    return validate_rules(data)


def evaluate(weather, rules):
    """Return the recommendations whose conditions all hold for this day's weather.

    weather: dict of Weather field values (result["weather"]).
    A rule is skipped if any field it tests is missing or not a finite number.
    At most rules["max_recommendations"] are returned, in priority order.
    Each item: {"id", "category", "message"}.
    """
    if not isinstance(weather, dict):
        return []

    recommendations = []
    for rule in rules["rules"]:
        if len(recommendations) >= rules["max_recommendations"]:
            break
        if all(_condition_holds(weather, condition) for condition in rule["conditions"]):
            recommendations.append(
                {"id": rule["id"], "category": rule["category"], "message": rule["message"]}
            )
    return recommendations


def _condition_holds(weather, condition):
    field, op, value = condition
    actual = weather.get(field)
    if not _is_number(actual):
        return False
    return OPERATORS[op](actual, value)


# ---------------------------------------------------------------------------
# Cached rules for normal use: read once per process after a successful load
# ---------------------------------------------------------------------------

_cached_rules = None
_rules_lock = threading.Lock()


def _get_rules():
    """Return the cached rules, loading them if needed. Raises RulesError."""
    global _cached_rules
    with _rules_lock:
        if _cached_rules is None:
            _cached_rules = load_rules()
        return _cached_rules


def get_recommendations(weather):
    """Recommendations for one day's weather. Never raises.

    If the rules file cannot be loaded, the error is logged and [] is returned,
    so the weather itself is never affected.
    """
    try:
        rules = _get_rules()
    except RulesError as error:
        logger.error("Weather rules could not be loaded: %s", error)
        return []
    return evaluate(weather, rules)
