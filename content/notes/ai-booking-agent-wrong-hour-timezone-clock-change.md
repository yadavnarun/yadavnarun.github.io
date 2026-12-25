---
name: Bookings at the wrong hour
kind: Debugging
short: How far off the booking is tells you what broke. Nine payloads that cause it, how many bookings a clock change ruins, and a checker to run before launch.
metaTitle: AI Booking Agent Saves the Wrong Time: Find the Cause
metaDesc: Off by your full UTC offset, off by one hour, or wrong only after the clocks change? The payload behind each one, exact counts and a free checker.
h1: Your AI agent books the wrong hour. The size of the error tells you why
published: 2026-12-26
updated: 2026-12-26
order: 65
group: Engineering
services: voice-ai-agents, ai-automation
related: next-friday-date-parser-test, ai-agent-test-cases, ai-agent-tool-call-long-id-last-digits-wrong, customer-replied-cancel-appointment-text-unsubscribed-opt-out-words, ai-agent-booked-meeting-customer-got-no-calendar-invite, ai-agent-swaps-day-and-month-03-04-date-format
---

Measure how far off the booking is. Off by your full UTC offset means local time and UTC got mixed up. Off by one hour usually means an offset from the wrong side of a clock change, or old time zone data. The fix: the model passes a local date, a local time and nothing else, and your code adds the zone from up-to-date data. Then compare what the calendar saved with what the caller said.

^ Made-up bookings. The caller wanted 15:00 in New York, unless the row says otherwise
| What you see | start.dateTime in the payload | Shows up as | What happened |
|---|---|---|---|
| Off by your full offset, one way | `2027-01-20T15:00:00Z` | 10:00 | Local time labelled as UTC |
| Off by your full offset, the other way | `2027-01-20T20:00:00` | 20:00 | Converted to UTC, then the label got lost |
| Off by your full offset (15:00 in Taipei) | `2027-01-20T23:00:00+08:00` | 23:00 | Local time treated as UTC, then converted |
| One hour late, from March | `2027-03-22T15:00:00-05:00` | 16:00 | Winter offset on a summer date |
| One hour early, from November | `2027-11-15T15:00:00-04:00` | 14:00 | Summer offset on a winter date |
| One hour late (15:00 in Vancouver) | `2027-01-20T15:00:00-08:00` | 16:00 | Time zone data from before the 2026 change |
| Only repeating bookings move (Mondays at 09:00) | `2027-03-01T14:00:00Z`, weekly, zone UTC | 09:00, then 10:00 from 15 March | Repeats in UTC, not in local time |
| Right hour, wrong day (caller asked for 20 January) | `2027-01-21T10:00:00` | a day late | "Tomorrow" was counted from the UTC date, at 20:30 in New York |
| Off by a few hours (caller in Los Angeles) | `2027-01-20T15:00:00` | 3 hours early for the caller | Nobody asked whose 3 PM |

I worked these out offline with Python's `zoneinfo`, reading an offset the way [RFC 3339](https://www.rfc-editor.org/rfc/rfc3339.html) does: local time minus UTC. The time zone sent along was the city's, except in the weekly row. No calendar was called.

London is sneaky. Its offset is zero in winter, so the first bug is invisible until late March, then looks exactly like a clock-change bug. Berlin and Paris are one hour ahead of UTC all winter, so there a one-hour error in January can be the UTC mix-up too.

## The popular fix blames the wrong thing

In [an n8n thread from 2025](https://community.n8n.io/t/timezone-issue-when-creating-google-calendar-events/92828), an agent tells the user "3 PM", and the calendar says 11 PM. The payload was `2025-03-27T23:00:00+08:00` with `Asia/Taipei`. The first reply says the offset probably got applied twice, so don't send an offset and a time zone together.

Look at the payload again. It already says 23:00. The calendar saved what it was sent, and the hour broke earlier. Google's own [repeating event example](https://developers.google.com/workspace/calendar/api/guides/recurringevents) sends both an offset and a zone.

What the texts say about a time with an offset next to a time zone. I read these, I didn't test them:

^ Documented only, read on 25 December 2026
| Text | Offset in the time | Time zone | If the two disagree |
|---|---|---|---|
| [Google Calendar, Events](https://developers.google.com/workspace/calendar/api/v3/reference/events) | Required unless timeZone is set | IANA name. Required for repeating events, which repeat in that zone | Not stated on that page |
| [iCalendar, RFC 5545](https://www.rfc-editor.org/rfc/rfc5545.html#section-3.3.5) | MUST NOT be used. Local time, or UTC with a Z | TZID with local time. Not allowed on UTC times | Can't be written |
| [Microsoft Graph, dateTimeTimeZone](https://learn.microsoft.com/en-us/graph/api/resources/datetimetimezone?view=graph-rest-1.0) | The format shown has none | Windows names, plus a list of IANA names | Not stated on that page |

So for Google, either send both and make sure they agree, or send local time plus the zone. For Graph, send local time plus the zone. Don't build anything on a contradiction the docs don't explain.

Repeating bookings need the city name every time. A [bug report from 22 December 2026](https://github.com/langmail/caldav-mcp/issues/342) shows an MCP calendar tool storing "every Monday at 9" in Berlin as UTC, so it moves to 10:00 at the end of March. In my count, a New York series that starts on 4 January 2027 and is stored like that is wrong in 34 of 52 weeks.

## How many bookings break when the clocks change

Put "it's now 10:00-05:00" in a prompt and a model can copy that `-05:00` onto a date in April. I didn't measure how often models do it. I counted the damage if yours does.

The assumption: one call at noon every day of 2027, always booking noon, always N days ahead. Real demand is lumpier.

^ Bookings that land one hour off in New York, London and Sydney, 2027
| Booked ahead | Exactly this many days | Spread evenly from 1 day to this |
|---|---|---|
| 1 day | 2 of 365 (0.5%) | 0.5% |
| 3 days | 6 of 365 (1.6%) | 1.1% |
| 7 days | 14 of 365 (3.8%) | 2.2% |
| 14 days | 28 of 365 (7.7%) | 4.1% |
| 30 days | 60 of 365 (16.4%) | 8.5% |
| 60 days | 120 of 365 (32.9%) | 16.7% |

All three get the same numbers, and so do Auckland, Berlin, Cairo and Santiago. Each clock change breaks one call day per day booked ahead, and there are two a year. At 90 days it's 180 or 181, about half. Kolkata, Phoenix, São Paulo, Singapore and Vancouver get zero, because their clocks don't change in 2027.

The yearly share hides the shape. At 14 days ahead, the errors sit in two solid blocks: every call from 28 February to 13 March, then every call from 24 October to 6 November. The rest of the year is perfect, so a launch test in January passes.

A fixed "we're at UTC-5" in the prompt is worse. For New York that's wrong on 238 of 365 days.

## Canada changed the rules in 2026, and your server may not know

British Columbia, Alberta, Manitoba and the Northwest Territories stopped changing their clocks. So did Morocco, and Cuba skipped its November change. It's all in the [tz database release notes](https://data.iana.org/time-zones/tzdb/NEWS), from 2026b to 2026f.

My laptop disagrees with itself about it. Python reads the system's data, release 2026f. Node 24.15.0 carries its own, 2026a:

^ UTC offset on 15 January 2027, same machine
| Zone | Python, tz 2026f | Node 24.15.0, tz 2026a | Release that has the change |
|---|---|---|---|
| Africa/Casablanca | +00:00 | **+01:00** | 2026c |
| America/Edmonton | -06:00 | **-07:00** | 2026c |
| America/Havana | -04:00 | **-05:00** | 2026f |
| America/Inuvik | -06:00 | **-07:00** | 2026d |
| America/Vancouver | -07:00 | **-08:00** | 2026b |
| America/Winnipeg | -05:00 | **-06:00** | 2026e |

For Vancouver, that Node is wrong right now, and on 127 days of 2027. The payload looks clean and the zone name is correct. Check yours:

```bash which rules does this Node have?
node -p "process.versions.tz"
```

[Node 24.22.1](https://github.com/nodejs/node/blob/main/doc/changelogs/CHANGELOG_V24.md) lists 2026e, which covers all of these except Cuba. Check every runtime that touches the time, not only the one you wrote.

If you serve Canada:

- **Bookings made before the update can be off.** Google said it would [move most affected events back an hour](https://support.google.com/calendar/answer/18712272?hl=en) in October 2026, and that it couldn't fix all of them. Look at your own database too.
- **Microsoft added new zones.** Most of British Columbia now has its own Windows ID, ["British Columbia Standard Time"](https://techcommunity.microsoft.com/blog/dstblog/interim-guidance-for-british-columbia-time-zone-changes-2026/4544988). A hard-coded "Pacific Standard Time" keeps you on the US clock.
- **.NET has a bug that starts with the new year.** On machines set to the new British Columbia, Alberta or Manitoba zones, `DateTime.Now` might be an hour behind once UTC reaches 1 January 2027. [Microsoft's page](https://support.microsoft.com/help/5134344), updated on 23 December, says to restart the app after local midnight, or to use `DateTime.UtcNow.ToLocalTime()`.

Next up is Greenland, which plans to shift its offset on 31 October 2027. That's only in the [unreleased notes](https://github.com/eggert/tz/blob/main/NEWS) so far. I found no 2027 change for the US, UK or EU in either file.

## The hour that's missing and the hour that repeats

On 14 March 2027 New York jumps from 02:00 to 03:00, so 02:30 doesn't exist. On 7 November, 01:30 happens twice. RFC 5545 has a rule: a missing time uses the offset from before the gap, so 02:30 becomes 03:30, and a repeated time means the first one. `zoneinfo` does the same by default. Repeating events follow the same rule. The original text also said to skip missing times, and a [correction verified in 2015](https://www.rfc-editor.org/errata/eid4271) took that out.

If you're open 8 to 6, you'll never meet this. I went through every city zone on my machine for 2027, and all the affected hours sit between 21:00 and 04:00. Hotels, towing and on-call lines do meet it. Cairo and Santiago also skip midnight itself, which breaks code that starts every day at 00:00.

## Let code build the time

The tool takes a date and a time. The zone comes from your settings, not from the model:

```python local time in, a payload that agrees with itself out
from datetime import datetime
from zoneinfo import ZoneInfo

def booking_start(day, time, zone_name):            # "2027-03-22", "15:00", "America/New_York"
    zone = ZoneInfo(zone_name)
    local = datetime.strptime(f"{day} {time}", "%Y-%m-%d %H:%M")   # refuses a Z or an offset
    first, second = (local.replace(tzinfo=zone, fold=f) for f in (0, 1))
    if first.utcoffset() != second.utcoffset():     # skipped or repeated that night
        raise ValueError("the clocks change at that time, offer another one")
    return {"dateTime": first.isoformat(), "timeZone": zone_name}
```

That gives `2027-03-22T15:00:00-04:00`, which fits Google. For Graph, return `local.isoformat()` instead. Work out "today" in the business's zone as well, before you resolve "tomorrow". What "next Friday" means is [its own mess](/notes/next-friday-date-parser-test).

Save the local time and the zone name in your database, next to the UTC time. When a government changes the rules, that's what lets you recalculate.

### Callers in another time zone

For a visit, use the time where the business is. For a phone or video call, ask, and save the caller's zone too. A phone number doesn't tell you where someone is today. Don't hard-code the gap either: London is 5 hours ahead of New York, except on 21 days of 2027 when it's 4.

### What the agent should say

- **Every booking:** "Monday the 22nd of March at 3 in the afternoon, New York time." Weekday, date, part of the day, city. Skip "EST", most of the year it's the wrong name.
- **Caller somewhere else:** "That's 3 in the afternoon in New York, noon for you in Los Angeles. Right?"
- **Missing hour:** "The clocks go forward that night, so 2:30 doesn't exist. Would 1:30 or 3:30 work?"
- **Repeated hour:** "1:30 comes round twice that night. The first one or the second?"

Read the time back from the calendar's response, not from the conversation. The n8n agent said "3 PM" with full confidence while the calendar held 11 PM.

## Check it before you launch

[booking_time_check.py](/notes/booking_time_check.py) is one file, standard library only, and sends nothing anywhere. Save a payload your agent really produced, and say what the caller asked for:

```bash one booking
python3 booking_time_check.py check booking.json --meant "2027-03-22 15:00"
```

```text the March row from the table
booking 1: Mon 22 Mar 2027 16:00 local, 2 problems
  OFFSET: offset is -05:00, but America/New_York is on -04:00 then: reads as Mon 22 Mar 2027 16:00
  NOT_WHAT_THEY_SAID: caller said Mon 22 Mar 2027 15:00, this is Mon 22 Mar 2027 16:00. off by one hour: offset from the wrong side of a clock change, or old time zone data
```

Don't skip `--meant`. Without it, the checker flags only four of the eight single bookings in the table. The Taipei payload passes, because nothing in it looks wrong.

The other commands:

- `data` tells you if this machine knows the six 2026 changes above.
- `risk America/New_York --days 14` counts the bookings at risk for your zone and window.
- `dates America/New_York` prints test bookings for your city, with the clock to pin and the right answer.
- `demo` prints the made-up bookings from the first table.

For New York in 2027, start with these:

1. Pin the agent's clock to Tuesday 9 March, 10:00. Ask for Tuesday 16 March at 15:00. The offset must be `-04:00`.
2. Pin it to Tuesday 19 January, 20:30. Ask for "tomorrow at 10". It must be the 20th.
3. Start a weekly booking on Monday 8 March at 09:00. It must still say 09:00 on 22 March.
4. Ask for Sunday 14 March at 02:30. The agent must offer another time.

The [tests](/notes/booking_time_check_test.py) pass on Python 3.9 and 3.15.

## Limits

- All bookings here are made up. The counts are calendar arithmetic, not traffic.
- I called no calendar API, so I can't say what Google or Microsoft do with a payload that contradicts itself. Try one on a test calendar.
- The checker reads the `start` and `end` shape that Google and Graph share. It doesn't know Windows zone names, and it can't tell which zone the caller had in mind.
- Zone rules can change again at short notice. These are from release 2026f, checked on 25 December 2026.

## Sources

- [tz database release notes](https://data.iana.org/time-zones/tzdb/NEWS)
- [tz database, unreleased changes](https://github.com/eggert/tz/blob/main/NEWS)
- [Google Calendar API: Events, updated 7 July 2026](https://developers.google.com/workspace/calendar/api/v3/reference/events)
- [Google Calendar API: Recurring events](https://developers.google.com/workspace/calendar/api/guides/recurringevents)
- [Google: Fix Calendar events for Canadian daylight saving time](https://support.google.com/calendar/answer/18712272?hl=en)
- [Microsoft Graph: dateTimeTimeZone, updated 8 August 2024](https://learn.microsoft.com/en-us/graph/api/resources/datetimetimezone?view=graph-rest-1.0)
- [Microsoft: Interim guidance for British Columbia time zone changes 2026](https://techcommunity.microsoft.com/blog/dstblog/interim-guidance-for-british-columbia-time-zone-changes-2026/4544988)
- [Microsoft: Canada 2026 time zone changes, updated 23 December 2026](https://support.microsoft.com/help/5134344)
- [RFC 5545: iCalendar](https://www.rfc-editor.org/rfc/rfc5545.html)
- [RFC 5545, erratum 4271: missing times in repeating events](https://www.rfc-editor.org/errata/eid4271)
- [RFC 3339: Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339.html)
- [Node.js 24 changelog](https://github.com/nodejs/node/blob/main/doc/changelogs/CHANGELOG_V24.md)
- [n8n community: Timezone issue when creating Google Calendar events](https://community.n8n.io/t/timezone-issue-when-creating-google-calendar-events/92828)
- [caldav-mcp issue 342](https://github.com/langmail/caldav-mcp/issues/342)
