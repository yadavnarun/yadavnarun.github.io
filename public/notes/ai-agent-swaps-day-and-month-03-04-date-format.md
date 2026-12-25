# Why did our AI agent book 4 March instead of 3 April?

URL: https://narun.in/notes/ai-agent-swaps-day-and-month-03-04-date-format
By Narun Yadav. Published 2026-12-26, updated 2026-12-26.

Your customer wrote 03/04/2027 with the day first, and something behind the agent read the month first. No error, just the wrong day. It can happen on 132 days of the year, whenever day and month are both 12 or less and different. On 25/04 many parsers quietly switch to day first, so your test passes. The fix: the tool only takes dates like 2027-04-03, and the agent repeats the date with the month as a word.

## First find out who swapped it

Open the log of the tool call and look at the date the model sent:

| Date in the tool call | Who swapped it |
| --- | --- |
| `03/04/2027` | Your parser, or the API you passed it to |
| `2027-03-04` | The model, before any code ran |
| `2027-04-03`, but the calendar has 4 March | Code after the tool call. Look for `dayfirst=True` |
| `2027-04-03`, and the calendar shows 04/03/2027 | Maybe nobody. That's 3 April on a US screen |

_The customer typed 03/04/2027 and meant 3 April_

## Why the test on the 25th passes

There's no month 25, so a month-first parser has two choices. Python's `strptime` with the US format raises an error. `new Date()` in Node and Sugar give you an `Invalid Date`, and parsedatetime hands back the current time with an empty flag. That's the lucky case: 221 of 365 dates fail, and you notice if your code checks for it.

The others swap the numbers and carry on. For dateparser and compromise-dates that's documented: [dateparser's settings page](https://dateparser.readthedocs.io/en/latest/settings.html) says a 15 that's no valid month "is swapped with Day's". So the same parser reads one customer month first and the next one day first.

It has bitten real bots. In [a Genesys thread from 2021](https://community.genesys.com/discussion/bot-flow-slot-in-built-date-error), a bot set to UK English read 01/08/2021 as 8 January and 31/08/2021 as 31 August. The product team's best guess, passed on in the thread: it tries US order first, then UK order if that doesn't fit.

If you test with random dates from the whole year, this is the chance that all of them miss the bug:

| Test dates | Chance you miss it |
| --- | --- |
| 1 | 63.8% |
| 3 | 26.0% |
| 5 | 10.6% |
| 7 | 4.3% |
| 10 | 1.1% |

_(233/365) to the power of n_

Real tests aren't random, people type a date from this week. I'm writing this on 26 December 2026. Every date up to 1 January is safe, and the first one that breaks is 2 January, which turns into 1 February.

Skip the luck and use these:

1. **3 April, as 03/04/2027.** In everything I ran, either all 132 dates were swapped or none, so one is enough.
2. **25 April, as 25/04/2027.** Only useful next to the first one. It shows if your parser refuses or switches order.
3. **2027-04-03.** Through the same parser, with the same settings.
4. **Not 4 April.** 04/04 is right in both orders. There are 12 of those a year.

## Two traps in the obvious fixes

**`dayfirst=True` in dateutil breaks ISO dates.** It fixes 03/04/2027 and then reads `2027-04-03` as 4 March. Same 132 days, same silence, in 2.9.0 and in 4.0.0. So you tell the model to send ISO, somebody turns on day first to be safe, and the bug is back. There's been [an open issue about it](https://github.com/dateutil/dateutil/issues/402) since 2017. For ISO strings use `dateutil.parser.isoparse` or `date.fromisoformat`.

**Day first is a preference too.** If a customer writes the US way, `dayfirst=True` and dateparser's `DMY` get 233 right and 132 wrong, the same bug in the mirror. Since [version 1.5.0](https://dateparser.readthedocs.io/en/latest/history.html), dateparser has `STRICT_DATE_ORDER: "all"`, which rejects 04/25/2027 under `DMY`. The 132 stay wrong, because no parser can know what 03/04 meant.

Dots, dashes, single digits and two-digit years didn't change anything. `3/4/2027`, `03-04-2027`, `03.04.2027` and `03/04/27` gave the same counts in every parser that isn't tied to one exact format. The CSV has them all.

One JavaScript extra: `new Date("2027-04-03")` is [midnight UTC](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Date). On a machine set to New York time, reading the local day back gave me 2 April, and one day early on all 365 dates. That's a time zone bug, and those have [their own note](https://narun.in/notes/ai-booking-agent-wrong-hour-timezone-clock-change).

## What's known about the models

I ran no model. [A benchmark from ETH Zurich](https://arxiv.org/html/2612.09501v2), revised on 23 December 2026, did. They took 1,999 dates from the web that can be read two ways, and told each model to answer AMBIGUOUS if the order isn't clear:

| Model | Ambiguous dates it flagged |
| --- | --- |
| Claude Haiku 5.5 | 96.9% |
| GPT-5.4 mini | 69.2% |
| Qwen3 4B, thinking off | 7.7% |

_Reported in MESSY DATETIMES, section 5.6. I read it, I didn't rerun it_

None of the parsers they tested signals the problem at all. These were single dates with no conversation around them, and the models had been told to look for it. Your agent has more context, but maybe no such instruction. So ask for it, and don't rely on it.

## The fix, in order

**1. Only take ISO in the tool.** I haven't measured this wording on a model:

**the date field of a booking tool**

```json
"date": {
  "type": "string",
  "format": "date",
  "description": "Visit date as YYYY-MM-DD, for example 2027-04-25. If the customer wrote numbers like 03/04 and both are 12 or less, ask which month they mean before calling this tool."
}
```

**2. Reject everything else in code.** `format` is [just an annotation by default](https://json-schema.org/understanding-json-schema/reference/type), so check that something enforces it. Python's `jsonschema` 4.26.0 accepted 03/04/2027 against that field until I passed a `FormatChecker`. A Pydantic `date` or Zod's `z.iso.date()` refuses it. Send the refusal back to the model as "use YYYY-MM-DD, ask if unsure", and don't repair it with a friendlier parser.

**3. Set the order on purpose.** A clean `2027-03-04` can still be a swap the model made, and no schema sees that. Your code can, because it has the customer's message:

**compare what the model sent with what the customer typed**

```python
import re
from datetime import datetime

TYPED = re.compile(r"(?<![\d/.-])(\d{1,2})(?:/|[.-](?=\d{1,2}[.-]\d{2}))(\d{1,2})(?!\d)")

def booking_date(iso, customer_words, day_first):
    day = datetime.strptime(iso, "%Y-%m-%d").date()        # refuses 03/04/2027
    typed = TYPED.search(customer_words)
    if typed:
        a, b = int(typed[1]), int(typed[2])
        if (day.day, day.month) != ((a, b) if day_first else (b, a)):
            raise ValueError("does not match what they typed, ask which month they mean")
    return day, f"{day:%A} {day.day} {day:%B} {day.year}"
```

Over all of 2027 it let 365 of 365 correct dates through and stopped 132 of 132 swapped ones. It also stops 04/25/2027 from a customer you had down as day first, which is a good moment to ask. It only looks at the first thing in the message that looks like a numeric date, so "24/7" sets it off too. It skips `03-04` and `03.04` without a year, because those could be a time or a range, and it skips dates with spaces like `03 / 04 / 2027`. A swap in one of those gets through.

`day_first` comes from the customer's locale, not from your server. In JavaScript, `Intl.DateTimeFormat(locale).formatToParts()` gives you the order. In Node 24, `en-GB`, `en-IN` and `es-MX` put the day first, `en-US` and `en-PH` the month. Plain `en` means month first, so a site that only stores the language gets US dates. `en-CA` and `en-ZA` start with the year, which tells you nothing about 03/04. Then ask.

**4. Limit how far ahead people can book.** A swap moves a date by at least 27 days. If you only take bookings up to 26 days ahead, every swap lands in the past or beyond the limit:

| Bookable up to | Still inside the window |
| --- | --- |
| 26 days ahead | 0% |
| 30 days | 0.6% |
| 60 days | 9.1% |
| 90 days | 17.0% |
| 365 days | 65.1% |

_Swapped dates that still look bookable. One call on every day of 2027, every distance equally likely_

Checking only for dates in the past stops half of them at best. The table assumes the parser keeps the year.

**5. Say the month by name.** "03/04 at 3, correct?" gets a yes from both customers.

- **Chat:** "Saturday 3 April 2027 at 3 pm. Shall I book it?"
- **Chat, not sure:** "Is that 3 April or 4 March?"
- **Voice:** "Saturday, the third of April, at three in the afternoon. Is that right?"

Build that line from the date you're about to save, not from the conversation. Give the voice the words, not the digits. The weekday helps too: 4 March 2027 is a Thursday. Same rule for the confirmation text and email.

## Test your own parser

[day_month_test.py](https://narun.in/notes/day_month_test.py) is one file, standard library only. Give it the function that turns text into a date, not the one that books:

**my_dates.py, a common "be helpful" parser**

```python
from datetime import datetime

def parse(text):
    try:
        return datetime.strptime(text, "%m/%d/%Y")
    except ValueError:
        return datetime.strptime(text, "%d/%m/%Y")
```

**python3 day_month_test.py my_dates.py:parse**

```text
my_dates.py:parse, 365 days of 2027
  written as   right  wrong  rejected
  DD/MM/YYYY     233    132         0  03 Apr became 04 Mar 2027
  D/M/YYYY       233    132         0  03 Apr became 04 Mar 2027
  DD-MM-YYYY       0      0       365
  DD.MM.YYYY       0      0       365
  DD/MM/YY         0      0       365
  YYYY-MM-DD       0      0       365
```

You don't need a clever library to get this bug. Two formats and a `try` will do.

For other languages, `--cmd "node my-dates.mjs"` sends one date per line and reads one answer per line. `--month-first` is for customers who write the US way. It exits with 1 if anything was silently wrong, so it fits in CI.

The rest: [the Python parsers](https://narun.in/notes/day_month_parsers.py) and [the JavaScript ones](https://narun.in/notes/day_month_parsers.mjs) from the first table, and [all counts as CSV](https://narun.in/notes/day-month-parser-results.csv).

## Limits

- All dates are generated. 132 of 365 is how many dates can go wrong, not how many of your bookings do.
- I tested bare dates, no sentences around them, one version of each library except dateutil. "Next Friday" is [a different test](https://narun.in/notes/next-friday-date-parser-test).
- I didn't run pandas. [Its docs](https://pandas.pydata.org/docs/reference/api/pandas.to_datetime.html) warn that `dayfirst=True` "is not strict".
- JavaScript engines may differ. [MDN says](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Date/parse) formats like this one are up to the implementation, and I only ran Node.

## Sources

- [MESSY DATETIMES, Gaere and von Wangenheim, version 2, 23 December 2026](https://arxiv.org/html/2612.09501v2)
- [dateparser settings](https://dateparser.readthedocs.io/en/latest/settings.html)
- [dateparser changelog](https://dateparser.readthedocs.io/en/latest/history.html)
- [dateutil parser docs, 4.0.0](https://dateutil.readthedocs.io/en/stable/parser.html)
- [dateutil issue 402: ISO-style and European-style dates at the same time](https://github.com/dateutil/dateutil/issues/402)
- [compromise-dates README](https://github.com/spencermountain/compromise/blob/master/plugins/dates/README.md)
- [chrono-node README](https://github.com/wanasit/chrono)
- [JSON Schema: format](https://json-schema.org/understanding-json-schema/reference/type)
- [MDN: Date](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Date)
- [MDN: Date.parse](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Date/parse)
- [pandas.to_datetime, 3.1.2](https://pandas.pydata.org/docs/reference/api/pandas.to_datetime.html)
- [Genesys forum: bot flow date slot error, 2021](https://community.genesys.com/discussion/bot-flow-slot-in-built-date-error)

---
Narun Yadav · mail@narun.in · Book a free 30-min call: https://l.narun.in/meet · https://narun.in
_Last updated 2026-12-23._
