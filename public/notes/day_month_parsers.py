"""The Python parsers from the article, one function per setting. For day_month_test.py:

    python3 day_month_test.py day_month_parsers.py:dateutil_default

Needs whichever library the function uses. Python 3.9+. MIT licence.
"""
import json
from datetime import date, datetime


def strptime_month_first(s): return datetime.strptime(s, "%m/%d/%Y")
def strptime_day_first(s): return datetime.strptime(s, "%d/%m/%Y")
def fromisoformat(s): return date.fromisoformat(s)


def dateutil_default(s):
    from dateutil import parser
    return parser.parse(s)


def dateutil_dayfirst(s):
    from dateutil import parser
    return parser.parse(s, dayfirst=True)


def dateutil_isoparse(s):
    from dateutil import parser
    return parser.isoparse(s)


def _dateparser(s, settings=None, **kw):
    import dateparser
    return dateparser.parse(s, settings=settings, **kw)


def dateparser_default(s): return _dateparser(s)
def dateparser_dmy(s): return _dateparser(s, {"DATE_ORDER": "DMY"})
def dateparser_en_gb(s): return _dateparser(s, locales=["en-GB"])
def dateparser_dmy_strict(s): return _dateparser(s, {"DATE_ORDER": "DMY", "STRICT_DATE_ORDER": "all"})
def dateparser_mdy_strict(s): return _dateparser(s, {"DATE_ORDER": "MDY", "STRICT_DATE_ORDER": "all"})


def _parsedatetime(s, locale):
    import parsedatetime
    cal = parsedatetime.Calendar(parsedatetime.Constants(locale, usePyICU=False),
                                 version=parsedatetime.VERSION_CONTEXT_STYLE)
    when, context = cal.parseDT(s)
    return when if context.hasDate else None


def parsedatetime_default(s): return _parsedatetime(s, "en_US")
def parsedatetime_en_au(s): return _parsedatetime(s, "en_AU")


def timefhuman_default(s):
    from timefhuman import timefhuman
    found = timefhuman(s)
    found = found[0] if isinstance(found, list) and found else found
    return found if isinstance(found, date) else None


def _babel(s, locale):
    from babel.dates import parse_date
    return parse_date(s, locale=locale)


def babel_en_us(s): return _babel(s, "en_US")
def babel_en_gb(s): return _babel(s, "en_GB")


def pydantic_date(s):
    from pydantic import TypeAdapter
    return TypeAdapter(date).validate_python(s)


def pydantic_date_from_json(s):
    from pydantic import TypeAdapter
    return TypeAdapter(date).validate_json(json.dumps(s))
