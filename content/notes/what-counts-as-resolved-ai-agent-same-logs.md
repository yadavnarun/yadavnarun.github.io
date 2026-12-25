---
name: What counts as resolved
kind: Experiment
short: One made-up log of 1,000 conversations, scored with six vendors' published rules. The rate went from 37.5% to 68.8% and only the wording changed.
metaTitle: What Counts as Resolved for an AI Agent? 8 Rates, 1 Log
metaDesc: I scored 1,000 made-up conversations with six vendors' definitions of resolved. Rates ran from 37.5% to 68.8%. Script, log and a definition to copy.
h1: What counts as "resolved"? Same conversations, eight different rates
published: 2026-12-26
updated: 2026-12-26
order: 34
group: Engineering
services: ai-automation, voice-ai-agents, architecture-review
related: questions-to-ask-ai-consultant, how-many-eval-runs, ai-agent-test-cases, how-many-past-tickets-to-scope-ai-agent, how-many-ai-agent-conversations-to-review-each-week, how-many-human-agents-after-ai-takes-calls, ai-agent-acceptance-criteria-pass-mark-contract, does-ai-agent-reply-count-as-first-response-time
---

There's no shared definition of "resolved", so ask for the rule before you trust the rate. I scored one log of 1,000 made-up conversations with six vendors' published rules and got anything from 37.5% to 68.8%. The bot had really solved 31.2%. What matters most is whether a customer who goes quiet counts as a yes. There's a definition to paste into your scope document below.

## Same log, eight rates

Each column is 1,000 conversations from my generator. "Simple" is mostly easy questions, "account" is people with account problems, "dropout" has lots of people walking away.

^ Share of conversations counted as resolved. Synthetic data, my reading of each public rule on 25 December 2026. Alphabetical order. This says nothing about how good any product is.
| Rule | Simple | Account | Dropout |
|---|---|---|---|
| Ada, automated resolution | 65.7% | 40.3% | 41.4% |
| Gorgias, automation rate | 80.9% | 58.3% | 75.8% |
| HubSpot, resolution rate | 77.2% | 56.5% | 59.6% |
| Intercom Fin, resolution rate | 82.2% | 61.4% | 63.7% |
| Intercom Fin, automation rate | 75.6% | 52.8% | 54.8% |
| Microsoft Copilot Studio, resolved | 85.4% | 68.8% | 73.3% |
| Zendesk, contained + verified | 73.2% | 48.5% | 52.6% |
| Zendesk, verified only | 62.6% | 37.5% | 36.6% |
| **What the bot really solved** | 62.5% | 31.2% | 27.8% |

I can print that last row because I made the data, so I know which answers were wrong. With real logs you don't get that row for free.

Three mixes I picked myself prove little, so the script also makes 300 random ones. Each kind of conversation gets up to three times rarer or more common, and I vary how fast people come back and how strict the reviewer is.

- The gap between the highest and lowest rate was 32 points in the middle case, and between 16 and 51 in 90% of the mixes. The smallest was 12.
- Copilot Studio's rule closes after 30 minutes, and two rules use a reviewer I had to fake. Without those three, the middle gap is still about 14 points.
- I paired the mixes up as if they were two bots. In 45 of 150 pairs, one rule put bot A ahead by 3 points or more while another put bot B ahead by 3 or more.
- Four more random seeds gave the same picture: a middle gap of 30 to 32 points, and 41 to 45 pairs out of 150.

So changing the rule can change which bot looks better.

## What the docs say

^ Published definitions, read on 25 December 2026. Alphabetical order.
| Vendor | Counted as resolved when | Clock | Divided by |
|---|---|---|---|
| [Ada](https://docs.ada.cx/docs/optimization/conversations/resolution-rate-optimization) | An AI review finds it relevant, accurate, safe and never handed off | Ends after 24 idle hours in web chat and social, 72 in email | [Resolved plus not resolved](https://docs.ada.cx/docs/optimization/performance/reports/performance-reports). With its new assessment, spam and bare greetings are left out |
| [Gorgias](https://docs.gorgias.com/en-US/5666070-510391b5092b4ac3afaf46a531bb86dc) | Handled start to finish with no human | [72 hours](https://docs.gorgias.com/en-US/billable-tickets-199385) without needing a human | Automated interactions plus human-handled tickets, no spam |
| [HubSpot](https://knowledge.hubspot.com/customer-agent/analyze-your-customer-agents-performance) | The agent shared a source or did an action, and the visitor didn't trigger a handoff | 72 hours after the visitor's last reply | "Percentage of conversations" |
| [Intercom Fin](https://www.intercom.com/help/en/articles/8205718-fin-ai-agent-outcomes) | The customer confirms, or leaves without asking for more | Final 48 hours after Fin's first answer | Resolution rate: chats Fin [could answer](https://www.intercom.com/help/en/articles/15599377-update-to-fin-performance-metrics). Automation rate: [all of them](https://www.intercom.com/help/en/articles/13533623-fin-ai-agent-automation-rate) |
| [Microsoft Copilot Studio](https://learn.microsoft.com/en-us/microsoft-copilot-studio/analytics-improve-agent-effectiveness) | The user confirms, or the session times out with nothing waiting on them | 30 minutes | Outcomes are for engaged sessions |
| [Zendesk](https://support.zendesk.com/hc/en-us/articles/9570369117338) | Contained: answered, no further request. Verified: an LLM review also agrees | 72 hours after the first message | All AI agent conversations, per [Macha](https://www.getmacha.com/blog/automated-resolution-vs-deflection) and [eesel](https://eesel.ai/blog/zendesk-ai-agent-metrics-resolution-rate) |

A forum post I found still gives [24 hours of silence](https://community.intercom.com/fin-product-feedback-member-group-49/fin-s-flawed-resolution-assumption-10516) for Fin. The help page now says 48 hours from the first answer, so read the page and not the forum.

These rules also moved this year. Zendesk brought in its tiers on 18 May 2026. Intercom changed which chats count as "involved", and its own example goes [from 33% to 50%](https://www.intercom.com/help/en/articles/15599377-update-to-fin-performance-metrics) with the same 250 resolved chats. Ada says its rate [may go up or down](https://docs.ada.cx/docs/optimization/conversations/resolution-rate-optimization) as it rolls out a new assessment from 10 November. If your chart jumped in 2026, check the definition before you thank the bot.

### On phone calls the clock is zero

Zendesk ends a voice conversation at hangup. Fin's voice version counts a resolution when the caller got at least one answer and then disconnects, or the call is ["disconnected for any reason"](https://www.intercom.com/help/en/articles/8205718-fin-ai-agent-outcomes). A caller who hangs up angry and one who hangs up happy can look the same. For a voice agent, the repeat call is the signal to track.

## Where the rules disagree

The rules mostly agree on the easy cases, like a customer who says thanks or asks for a person right away. Here are five endings where they split:

^ How my script scores five awkward endings. Reviewer means the AI review decides.
| Rule | Wrong answer, customer goes quiet | "That didn't help", then gone | Bot asks something, customer gone | A colleague jumps in unasked | Back after 60 hours, wants a person |
|---|---|---|---|---|---|
| Ada | Reviewer | Reviewer | Reviewer | No | Reviewer |
| Gorgias | Yes | Yes | Left out | No | No |
| HubSpot | Yes | Yes | No | Yes | No |
| Intercom Fin | Yes | No | No | Yes | Yes |
| Microsoft Copilot Studio | Yes | Yes | No | Yes | Yes |
| Zendesk, contained + verified | Yes | No | No | No | No |
| Zendesk, verified only | Reviewer | No | No | No | No |

Look at the first column. Without a reviewer, a wrong answer followed by silence is a win everywhere. It isn't a bug in one product. A log can't tell you why somebody left.

The docs don't settle every cell. Where I had to choose:

- The HubSpot and Gorgias rules I read only mention people getting involved, so a "that didn't help" with no handoff counts as resolved. I took them literally.
- Ada and Zendesk don't spell out a colleague stepping in unasked. I said not resolved.
- Intercom's [outcomes page](https://www.intercom.com/help/en/articles/8205718-fin-ai-agent-outcomes) still counts a chat when a teammate joins after Fin's answer and the customer hadn't asked for more. Its [automation rate page](https://www.intercom.com/help/en/articles/13533623-fin-ai-agent-automation-rate) says "Take over from Fin" counts as escalated. I followed the first one.
- For a chat that dies on a Fin question, Intercom's [metrics glossary](https://fin.ai/help/en/articles/13975807-reporting-metrics-attributes) counts it as involved, but its [August update](https://www.intercom.com/help/en/articles/15599377-update-to-fin-performance-metrics) leaves out people who go idle after their first message. I kept it in. Leaving it out lifts Fin's resolution rate from 61.4% to 66.0% in the account log.
- Gorgias doesn't say where a chat goes if the bot asked something and nobody replied. I left it out.
- HubSpot doesn't say if bare greetings are in the base. I kept them in.
- Zendesk's announcement with the rate formula wants a login, so that formula comes from the two blogs linked above.
- For Copilot Studio I used its generative mode, and scored only the first session.

## Which clause moves the number

Now the useful bit. I wrote my own definition, then changed one clause at a time on the same 300 random mixes.

^ Points added to or taken from the rate by changing one clause. 300 random synthetic mixes.
| Change | Middle case | 90% of mixes |
|---|---|---|
| Silence doesn't count, only a clear yes | -44.7 | -71.8 to -21.1 |
| Window of 30 minutes instead of 7 days | +17.3 | +7.3 to +31.0 |
| Divide only by chats the bot answered | +7.5 | +2.6 to +15.7 |
| Ignore people who come back on another channel | +5.5 | +1.5 to +15.3 |
| Window of 24 hours | +4.8 | +1.7 to +9.3 |
| Divide by everything, spam included | -2.5 | -7.6 to -0.6 |
| A colleague stepping in is fine | +2.3 | +0.8 to +8.1 |
| Window of 72 hours | +1.9 | +0.5 to +4.2 |

People argue about 24 or 72 hours. In my data that was one of the smaller choices. Silence and the denominator were bigger. That depends on how fast people come back, which I made up, so run it on your own log before you quote it.

My definition isn't the truth either. It came out above what the bot really solved in all 300 mixes, by 13 points in the middle case. No window fixes that, because the missing piece is the customer who got a wrong answer and never said so. You have to read some of those.

## A definition you can paste

Change the numbers if you like. Don't leave one out.

```text scope-definition.txt
RESOLVED BY THE AI AGENT

Unit. One conversation: a chat thread, an email thread or a phone call.

Denominator. Every conversation where the customer asked for something,
including ones the agent never answered or handed over at once. Spam, tests and
greetings with no request are left out, and we report how many.

Resolved. The agent gave an answer or finished the task, and none of the
following happened within the silence window.

Silence window. 7 days from the customer's first message. Until then the
conversation is "pending" and isn't in any rate.

Reopen rule. If the customer says it didn't help, or comes back about the same
issue on any channel we can match, it's not resolved. After 7 days the result is
final and a new contact is a new conversation.

Handoff rule. If a person replies or takes over for any reason, or the customer
asks for one, it's not resolved by the agent. It stays in the denominator.
Handoffs we designed on purpose get their own line, so they don't read as
failures.

Silence. Report "customer confirmed" and "customer went quiet" separately, next
to the total. Each month a person reads 100 randomly picked quiet ones and we
report how many were actually right.

Changes. If this wording changes, we show at least one month under both versions.
```

The 7 days start at the first message so there's one clear end date. For slow email threads, start from the agent's last answer.

Reading 100 quiet chats gives you a share that's good to about 10 points either way, at 95% confidence. Rough, but enough to see if a third of your quiet pile is wrong. [This note](/notes/how-many-eval-runs) has the maths if you want it tighter, and [this one](/notes/ai-agent-test-cases) is about how to pick conversations.

If you get quoted a rate, ask for the count of each: confirmed, quiet, handed over, pending, left out. Those five counts tell you a lot more than one percentage.

## Run it on your own log

It's one file, [resolved-rules.py](/notes/resolved-rules.py), plain Python 3.9+, nothing to install. The account log from the table is [here as a CSV](/notes/resolved-rules-log.csv).

```bash
python3 resolved-rules.py                             # all the tables above
python3 resolved-rules.py --grid                      # each rule against each kind of ending
python3 resolved-rules.py --log resolved-rules-log.csv
```

Your export needs one row per conversation. Times are hours since the first message:

```text your-log.csv
id,kind,solved,judge,events
c1,,,,0 customer ask|0.01 bot answer|0.05 customer thanks
c2,,,,0 customer ask|0.01 bot answer|36.3 customer human|36.32 bot handoff
```

Leave `solved` and `judge` empty if you don't have them. The two rules that need a reviewer then say "needs judge", and everything else still works.

## What this doesn't show

- The conversations are generated. The shares, the return times and the reviewer that passes half of the wrong answers are my guesses. The ranges are more useful than any single number.
- The rules are my reading of public pages. No vendor's code ran here, and their dashboards may treat edge cases differently.
- Every made-up conversation is short, one question and one answer. Nobody comes back in the first 36 minutes, so Copilot Studio's 30-minute rule never sees a return.
- I scored text rules only. Things like HubSpot's lead qualification or Fin's planned handoffs aren't in the log.

## Who already did part of this

[Chatbase](https://www.chatbase.co/blog/deflection-vs-resolution) and [Macha](https://www.getmacha.com/blog/automated-resolution-vs-deflection) both have good tables of what vendors count. [Richpanel](https://www.richpanel.com/learn/ai-resolution-rate-benchmark-2026) makes the case for a stated denominator and a 7-day reopen window. [Drag](https://www.dragapp.com/blog/ai-support-agent-resolution-rates/) says one queue measured four ways can span thirty points. [eesel](https://www.eesel.ai/blog/deflection-vs-resolution-rate) goes through nine helpdesks and has a calculator. I didn't find anyone who had scored one log with several vendors' rules and published both the log and the script, so that's what I added.

## Quick answers

### What counts as a resolved conversation for an AI agent?

It depends on who's counting. Some rules need an AI reviewer to agree, others count any chat where the customer got an answer and went quiet. Write down four things: how long you wait, what happens on a return, what happens on a handoff, and what you divide by.

### Is resolution rate the same as containment or deflection?

No. Containment says no person joined. It doesn't say the problem got solved. In my account log 60.0% of conversations never had a person in the thread, and the bot had solved 31.2% of the real requests.

### How long should you wait before calling a conversation resolved?

I'd use 7 days and call it pending until then. The published clocks I read run from 30 minutes to 72 hours for chat. In my made-up data, going from 7 days to 72 hours added about 2 points, and going down to 30 minutes added about 17.

### Should a customer who goes silent count as resolved?

Count them, but on their own line, and read a random sample every month. If you only count a clear yes you throw out good answers too. In my account log, 8.0% of customers said thanks and the bot had solved far more than that. If you count all silence you also count people who gave up.

## Sources

- [Ada: resolution rate optimization](https://docs.ada.cx/docs/optimization/conversations/resolution-rate-optimization)
- [Ada: performance reports, with the rate formula](https://docs.ada.cx/docs/optimization/performance/reports/performance-reports)
- [Gorgias: how AI and automation metrics are calculated](https://docs.gorgias.com/en-US/5666070-510391b5092b4ac3afaf46a531bb86dc)
- [Gorgias: billable events, with the 72-hour rule](https://docs.gorgias.com/en-US/billable-tickets-199385)
- [HubSpot: analyze your customer agent's performance (2 December 2026)](https://knowledge.hubspot.com/customer-agent/analyze-your-customer-agents-performance)
- [Intercom: Fin AI Agent outcomes](https://www.intercom.com/help/en/articles/8205718-fin-ai-agent-outcomes)
- [Intercom: update to Fin performance metrics (31 August 2026)](https://www.intercom.com/help/en/articles/15599377-update-to-fin-performance-metrics)
- [Intercom: reporting metrics glossary](https://fin.ai/help/en/articles/13975807-reporting-metrics-attributes)
- [Intercom: Fin automation rate (9 November 2026)](https://www.intercom.com/help/en/articles/13533623-fin-ai-agent-automation-rate)
- [Microsoft: Copilot Studio agent effectiveness (4 November 2026)](https://learn.microsoft.com/en-us/microsoft-copilot-studio/analytics-improve-agent-effectiveness)
- [Zendesk: automated resolution tiers](https://support.zendesk.com/hc/en-us/articles/9570369117338)
- [Intercom community: Fin's resolution assumption](https://community.intercom.com/fin-product-feedback-member-group-49/fin-s-flawed-resolution-assumption-10516)
- [Macha: deflection against automated resolution](https://www.getmacha.com/blog/automated-resolution-vs-deflection)
- [eesel: reading Zendesk's new rate](https://eesel.ai/blog/zendesk-ai-agent-metrics-resolution-rate)
- [eesel: how nine helpdesks count AI success](https://www.eesel.ai/blog/deflection-vs-resolution-rate)
- [Chatbase: deflection vs resolution](https://www.chatbase.co/blog/deflection-vs-resolution)
- [Richpanel: resolution rate methodology](https://www.richpanel.com/learn/ai-resolution-rate-benchmark-2026)
- [Drag: AI support agent resolution rates](https://www.dragapp.com/blog/ai-support-agent-resolution-rates/)
