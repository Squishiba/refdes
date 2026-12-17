"""Project date-format validation and strict calendar-date parsing."""

from __future__ import annotations

import re
from datetime import date
from functools import lru_cache

DEFAULT_DATE_FORMAT = "YYYY-MM-DD"
_FORMAT_RE = re.compile(r"^(YYYY|MM|DD)([-/.])(YYYY|MM|DD)\2(YYYY|MM|DD)$")
_TOKEN_PATTERNS = {
    "YYYY": r"(?P<year>\d{4})",
    "MM": r"(?P<month>\d{2})",
    "DD": r"(?P<day>\d{2})",
}


def validate_format(value: object) -> str:
    """Return a supported format string or reject it."""
    if not isinstance(value, str):
        raise TypeError("must be a string using YYYY, MM, and DD placeholders")
    match = _FORMAT_RE.fullmatch(value)
    if match is None or {match.group(1), match.group(3), match.group(4)} != {
        "YYYY",
        "MM",
        "DD",
    }:
        raise ValueError(
            "must use YYYY, MM, and DD exactly once, separated by one repeated '-', '/', or '.'"
        )
    return value


@lru_cache(maxsize=6)
def _value_pattern(date_format: str) -> re.Pattern[str]:
    validated = validate_format(date_format)
    first, _separator, second, third = _FORMAT_RE.fullmatch(validated).groups()  # type: ignore[union-attr]
    return re.compile(
        "^"
        + _TOKEN_PATTERNS[first]
        + r"(?P<separator>[-/.])"
        + _TOKEN_PATTERNS[second]
        + r"(?P=separator)"
        + _TOKEN_PATTERNS[third]
        + "$"
    )


def describe_value(value: object) -> str:
    """Render a YAML-sourced field value for a diagnostic message.

    YAML resolves an unquoted ISO date (`2026-01-05`, and a timestamp) to a
    `date`/`datetime` in *every* field, not only a `date`-typed one, so any
    message that formatted the value with `!r` told the author
    `datetime.date(2026, 1, 5) is not a valid date` -- a Python constructor
    call, not the text they typed. A date/datetime renders here as its plain
    ISO text; everything else keeps `repr`, so a string stays quoted exactly
    as it reads today.
    """
    if isinstance(value, date):  # datetime is a date subclass
        return value.isoformat()
    return repr(value)


def format_date(value: date, date_format: str) -> str:
    """Render one calendar date in the project's configured format -- the
    write-side counterpart of `parse_date`, so a date the tool creates (a new
    log entry's `date:`, say) is spelled the way the project spells dates and
    reparses as the same day. The format is validated first, so this can only
    ever produce what `parse_date` accepts."""
    validated = validate_format(date_format)
    first, separator, second, third = _FORMAT_RE.fullmatch(validated).groups()  # type: ignore[union-attr]
    parts = {
        "YYYY": f"{value.year:04d}",
        "MM": f"{value.month:02d}",
        "DD": f"{value.day:02d}",
    }
    return separator.join((parts[first], parts[second], parts[third]))


def parse_date(value: object, date_format: str) -> date:
    """Parse one strict date, accepting ``-``, ``/``, or ``.`` separators."""
    match = _value_pattern(date_format).fullmatch(str(value))
    if match is None:
        raise ValueError(f"date does not match {date_format}")
    return date(
        int(match.group("year")),
        int(match.group("month")),
        int(match.group("day")),
    )


# A date-span token for the split trigger `split.*.date_span`
# (docs/design/file-splitting.md §2): days, weeks, months, years. Months
# are 30 days and years 365 -- the trigger compares newest-minus-oldest
# within a chunk, and the token is a budget, not calendar arithmetic.
_SPAN_RE = re.compile(r"\A(\d+)(d|w|mo|y)\Z")
_SPAN_DAYS = {"d": 1, "w": 7, "mo": 30, "y": 365}


def parse_span(value: object) -> int | None:
    """A date-span token (`30d`, `8w`, `3mo`, `1y`) as days; None for
    anything that is not one. A bare number is not a span: the unit is
    what makes `3` mean three of anything at all."""
    match = _SPAN_RE.fullmatch(str(value).strip())
    if match is None:
        return None
    return int(match.group(1)) * _SPAN_DAYS[match.group(2)]
