---
name: What date is "next Friday"?
kind: Experiment
short: Six date parsers, 53 things callers say, every day of the week. Where they disagree for good reasons, where they're wrong, and what to read back.
metaTitle: Next Friday in Date Parsers: 6 Libraries Tested
metaDesc: What dateparser, chrono-node, parsedatetime, timefhuman, Sugar and compromise-dates do with next Friday, and which phrases need a read-back.
h1: What date does "next Friday" become? I asked six date parsers
published: 2026-12-26
updated: 2026-12-26
order: 21
group: Engineering
services: voice-ai-agents, ai-automation
related: phone-audio-sounds-wrong-voice-agent, parse-spoken-phone-number-double-triple-hindi, ai-agent-test-cases, agent-tests-that-pass-without-testing, ai-booking-agent-wrong-hour-timezone-clock-change, ai-agent-swaps-day-and-month-03-04-date-format
---

Say "next Friday" on a Wednesday, and dateparser and timefhuman book you in two days. chrono-node, compromise-dates, parsedatetime and Sugar book you in nine. Both are fair readings, so your bot has to ask. Other answers are plain wrong: dateparser 1.5.1 turns "two weeks from today" into two weeks ago, even with its future setting on. Three of the six put "day after tomorrow" on tomorrow.

^ "next Friday", days ahead of today. Latest releases on 24 December 2026. The "prefer future" settings change nothing here
| Parser | Mon | Tue | Wed | Thu | Fri | Sat | Sun |
|---|---|---|---|---|---|---|---|
| chrono-node 2.10.3 | 11 | 10 | 9 | 8 | 7 | 6 | 5 |
| compromise-dates 3.13.0 | 11 | 10 | 9 | 8 | 7 | 6 | 5 |
| dateparser 1.5.1 | **4** | **3** | **2** | **1** | 7 | 6 | 5 |
| parsedatetime 2.7 | 11 | 10 | 9 | 8 | 7 | 6 | 5 |
| sugar 2.0.6 | 11 | 10 | 9 | 8 | 7 | 6 | **12** |
| timefhuman 0.1.5 | **4** | **3** | **2** | **1** | **0** | 6 | 5 |

The 0 is timefhuman calling today "next Friday" when today is Friday. I count that one as an error. The rest is disagreement. I also ran every weekday against every "next Monday" to "next Sunday": all six agree on 15 of 49 pairs.

## Nobody is right about "next Friday"

People split on this too. A [2019 Lund University thesis](https://lup.lub.lu.se/student-papers/search/publication/8989301) tested "next" and "last" with days and months. For days, its abstract says the confusion was worst 3 to 4 days out and lowest 1 day out. So "next Friday" is messiest on Monday and Tuesday. A [2020 language note](https://www.antidote.info/en/blog/reports/theres-always-next-week) adds why it clears up: one day before, you'd just say "tomorrow". That makes dateparser's 1 on a Thursday the shakiest answer in its row.

The libraries chose on purpose:

- **dateparser** added "next Friday" [in 1.5.0](https://dateparser.readthedocs.io/en/latest/history.html), November 2026, as the closest one after today.
- **compromise-dates** [documents the opposite](https://github.com/spencermountain/compromise/blob/master/plugins/dates/README.md): on a Tuesday, "next wednesday" is a week after tomorrow. It also lists other parsers that say tomorrow.
- **Duckling**, which I read and didn't run, has a [test](https://github.com/facebook/duckling/blob/main/Duckling/Time/EN/Corpus.hs) where "next wednesday" on a Tuesday is eight days away.

So switching library only switches which callers you get wrong.

## The answers that are just wrong

For these I wrote down every date a caller could fairly mean, plus the time if they said one, and only counted an answer as wrong if it matched none of them. Every parser had its future setting on, if it has one.

^ Today is Wednesday 13 January 2027. 15 of the 25 phrases that went wrong that day, the CSV has the rest
| Caller says | Should be | What came back |
|---|---|---|
| day after tomorrow | Fri 15 Jan | chrono-node, parsedatetime, timefhuman: Thu 14 Jan |
| the day after tomorrow | Fri 15 Jan | parsedatetime, timefhuman: Thu 14 Jan |
| 3 days from today | Sat 16 Jan | dateparser: today |
| two weeks from today | Wed 27 Jan | dateparser: **Wed 30 Dec** |
| a week from tomorrow | Thu 21 Jan | chrono-node, timefhuman: Wed 20 Jan. Sugar: Wed 27 Jan |
| a week from Friday | Fri 22 Jan | chrono-node, timefhuman: Wed 20 Jan |
| Friday next week | Fri 22 Jan | parsedatetime: Wed 20 Jan. timefhuman: Fri 15 Jan |
| this coming Friday | Fri 15 Jan | compromise-dates: Fri 22 Jan |
| last Friday | Fri 8 Jan | chrono-node: Fri 15 Jan |
| the 5th | Fri 5 Feb | dateparser: Thu 13 May. timefhuman: Tue 5 Jan |
| the first of next month | Mon 1 Feb | chrono-node: Sat 13 Feb |
| the last day of the month | Sun 31 Jan | parsedatetime: Tue 12 Jan |
| tomorrow at 3 | Thu 14 Jan, at 3 | dateparser, parsedatetime: right day, the 3 is gone. Sugar: **1 March 2001** |
| tomorrow at half past 2 | Thu 14 Jan, at 2:30 | chrono-node, parsedatetime, timefhuman: right day, no 2:30. Sugar: 1 February 2001 |
| in half an hour | 10:47 | parsedatetime, timefhuman: 11:17 |

A few of these have a story:

- **dateparser** reads "from today" as "0 days ago", and the "ago" flips the two weeks. "Two weeks from now" and "in two weeks" work.
- **Sugar** falls back to JavaScript's own `Date` when it doesn't understand you. In Node 24, `new Date("tomorrow at 3")` really is 1 March 2001.
- **compromise-dates** says in its README that "this coming wednesday" on a Tuesday is tomorrow. The version I ran says eight days.

Some of it is already reported. chrono-node has open issues for ["day after tomorrow"](https://github.com/wanasit/chrono/issues/170), since 2017, and for ["3 days from today"](https://github.com/wanasit/chrono/issues/693), which only went wrong for me with `forwardDate` off, plus open pull requests for [one](https://github.com/wanasit/chrono/pull/691) and [the other](https://github.com/wanasit/chrono/pull/692). parsedatetime's [changelog for 2.8](https://github.com/bear/parsedatetime/blob/main/CHANGES.txt), which isn't out yet, lists fixes for "the day after tomorrow", "friday of next week" and "half an hour". Rerun this before you trust the table.

## What the settings fix

With default settings, a bare "Friday" on that Wednesday is *last* Friday in dateparser. Fine for scraping old web pages, terrible for bookings. chrono-node picks the closest Friday, so on a Monday you also get last week's.

^ Phrases out of 53 that went wrong on at least one day of the week. Not a ranking, I picked the phrases
| Parser | Default | With the future setting | Setting |
|---|---|---|---|
| chrono-node | 20 | 11 | [`forwardDate: true`](https://github.com/wanasit/chrono#parsing-options) |
| compromise-dates | 6 | | none, it leans forward already |
| dateparser | 10 | 5 | [`PREFER_DATES_FROM: "future"`](https://dateparser.readthedocs.io/en/latest/settings.html) |
| parsedatetime | 15 | | forward by default |
| sugar | 11 | 6 | `{ future: true }` |
| timefhuman | 15 | | forward by default |

Turn it on. Then know what it costs: `forwardDate` is what moves "last Friday" into the future in chrono-node. Without it, that phrase was right.

A low number can also mean the parser stayed quiet. dateparser gave no answer at all for 14 of the 53 phrases. For a booking that's the good kind of failure, because you know to ask.

One trap if you use parsedatetime: since [2.7](https://github.com/bear/parsedatetime/blob/main/CHANGES.txt), the second thing `parseDT()` returns is an object, and it's truthy even for "banana". Check `ctx.hasDateOrTime`. My first run got this wrong and counted a pile of "I don't know" as dates.

## Check that the parser used every word

In chrono-node, parsedatetime and timefhuman, most errors have the same shape. The parser finds a piece it knows, like "tomorrow", and silently drops the rest. All three can tell you which text they matched, so compare it with what the caller said:

```js chrono-node, refuse an answer that skipped words
const chrono = require("chrono-node");

function readDate(phrase, now) {
  const [hit] = chrono.parse(phrase, now, { forwardDate: true });
  if (!hit) return { ask: "no date found" };
  const words = s => s.toLowerCase().match(/[\w\/]+/g) ?? [];
  const used = words(hit.text);
  const skipped = words(phrase).filter(w => !used.includes(w) && !["on", "the", "at"].includes(w));
  if (skipped.length) return { ask: "parser ignored: " + skipped.join(" ") };
  const date = hit.start.date();
  return date < now ? { ask: "that's in the past" } : { date };
}
```

```text four phrases on that Wednesday, run with TZ=UTC
day after tomorrow        {"ask":"parser ignored: day after"}
tomorrow at half past 2   {"ask":"parser ignored: half past 2"}
a week from Friday        {"ask":"parser ignored: from friday"}
tomorrow at 3pm           {"date":"2027-01-14T15:00:00.000Z"}
```

Give it only the date part of the sentence, otherwise "can I come" counts as skipped too. I ran the same two checks, skipped words and dates in the past, over all 371 questions per parser. Phrases like "last Friday" were allowed to be in the past:

^ What the two checks stop, with the future setting on where there is one
| Parser | Bad answers | Stopped | Good answers stopped too |
|---|---|---|---|
| chrono-node | 74 | 67 | 38 |
| compromise-dates | 34 | 2 | 0 |
| dateparser, past check only | 35 | 14 | 0 |
| parsedatetime | 90 | 70 | 37 |
| sugar, past check only | 30 | 15 | 0 |
| timefhuman | 85 | 83 | 50 |

A good answer that gets stopped costs one extra question. compromise-dates reports the whole phrase as matched even when it gets the day wrong, so the check can't help there. And no check like this can catch "next Friday", because the parser did use every word.

## The read-back list

^ Ask, even if the parser sounds sure
| Caller says | What's unclear | When to ask |
|---|---|---|
| next Friday | The nearest one, or the one after | Any day except a Friday |
| Friday, this Friday, Friday at 3pm | Today, or in a week | On a Friday |
| Friday next week | Does the week start on Sunday or Monday? | On a Sunday |
| a week from Friday, Friday week | Counting from today, or from the next one | On a Friday |
| 5/6 | 5 June or 6 May | When both numbers are 12 or less and different |
| tomorrow at 3, at half past 2 | Morning or afternoon | Unless your opening hours settle it |
| this weekend, next weekend, next week, early next week, end of the week, end of the month, in a couple of days | No single day was said | Always |

Swap in any weekday, with one exception: "Sunday next week" depends on where your week starts on every day except a Sunday.

For "next Friday", offer both dates by name. "Friday the 15th or Friday the 22nd?" takes a second to answer:

```python both readings, no library
from datetime import date, timedelta

def next_weekday_readings(today, weekday):          # Monday is 0
    nearest = today + timedelta((weekday - today.weekday() - 1) % 7 + 1)
    if weekday == today.weekday():
        return [nearest]                            # "next Friday" on a Friday: in 7 days
    return [nearest, nearest + timedelta(7)]

next_weekday_readings(date(2027, 1, 13), 4)         # Friday 15 January, Friday 22 January
```

For everything else in the error table, say the full date back before you book: weekday, day and month. The weekday matters, because "Thursday the 14th" is how a caller notices that you lost a day.

Thirteen phrases came out right in all six, every day: today, tomorrow, yesterday, in 3 days, in three days, three days from now, in a week, in two weeks, January 20th, 20 January, tomorrow at 3pm, tomorrow at noon and in an hour.

## Limits

- I wrote the 53 phrases and the fair readings myself. They're no sample of real calls. If you disagree with a reading, it's one line in the script.
- English only, typed text, one week in January 2027. I repeated it for three other weeks: the "next Friday" table was identical, the error counts moved with the calendar.
- "Now" was fixed at 10:17 UTC. Time zones are another good way to lose a day, and I didn't test them.
- I didn't test any language model, so this says nothing about how they handle dates.

Files: [the script](/notes/date-phrase-test.py) runs all of this with whichever parsers you have installed, [every answer as CSV](/notes/date-phrase-results.csv), and [the read-back list as CSV](/notes/date-read-back-list.csv), including the phrases to confirm because parsers get them wrong.

## Sources

- [chrono-node README](https://github.com/wanasit/chrono)
- [chrono issue 170: "Day After Tomorrow"](https://github.com/wanasit/chrono/issues/170)
- [chrono issue 693: "3 days from today"](https://github.com/wanasit/chrono/issues/693)
- [compromise-dates README](https://github.com/spencermountain/compromise/blob/master/plugins/dates/README.md)
- [dateparser changelog](https://dateparser.readthedocs.io/en/latest/history.html)
- [dateparser settings](https://dateparser.readthedocs.io/en/latest/settings.html)
- [Duckling English time tests](https://github.com/facebook/duckling/blob/main/Duckling/Time/EN/Corpus.hs)
- [parsedatetime changelog](https://github.com/bear/parsedatetime/blob/main/CHANGES.txt)
- [Johanna Wohlin, "See you next Tuesday", Lund University, 2019](https://lup.lub.lu.se/student-papers/search/publication/8989301)
- [Antidote: There's Always Next Week, 2020](https://www.antidote.info/en/blog/reports/theres-always-next-week)
