---
name: How many past tickets to read
kind: Experiment
short: 300 random tickets covered about 92% of the volume on two public datasets. One busy week of city requests did much worse, and looked finished anyway.
metaTitle: How Many Past Tickets to Read Before You Scope an AI Agent
metaDesc: 300 random tickets covered about 92% of volume on two public datasets, 500 about 95%. When to stop reading, how one week can fool you, and a small script.
h1: How many past tickets should you read before you scope an AI agent?
published: 2026-12-25
updated: 2026-12-25
order: 44
group: Engineering
services: ai-automation, voice-ai-agents, architecture-review
related: ai-agent-test-cases, what-counts-as-resolved-ai-agent-same-logs, questions-to-ask-ai-consultant, how-many-ai-agent-conversations-to-review-each-week, how-many-human-agents-after-ai-takes-calls
---

Read 300 to 500 past tickets, picked at random across a whole year. On two public datasets with 150 to 200 contact reasons each, 300 covered about 92% of the volume and 500 about 95%. Broad labels need around 100. Very fine ones need well over 1,000. Stop when no more than 7 in every 100 tickets you've read have a reason you saw only once. Don't read just one week. It can look finished when it isn't.

## What each extra hundred buys you

"Covered" means this: add up the yearly volume of every reason that showed up in your sample at least once. If it's 92%, then 8 in 100 contacts that year were about something you never saw.

^ Share of the year's volume covered by a random sample. Average of 1,000 samples, with the range that 90% of them fell in.
| Tickets read | City requests, 193 types | Insurance complaints, 154 reasons | City phone calls, 2,166 topics |
|---|---|---|---|
| 50 | 67% (61 to 73) | 71% (64 to 77) | 23% (19 to 27) |
| 100 | 79% (74 to 83) | 82% (78 to 86) | 36% (32 to 41) |
| 200 | 88% (85 to 91) | 90% (87 to 92) | 52% (49 to 55) |
| 300 | 92% (90 to 94) | 93% (91 to 95) | 61% (58 to 63) |
| 500 | 95% (94 to 97) | 95% (94 to 96) | 71% (69 to 73) |
| 1,000 | 98% (97 to 98) | 97% (97 to 98) | 81% (80 to 83) |

The sets are New York's [311 service requests](https://data.cityofnewyork.us/d/erm2-nwe9) (4.0 million in the year), [insurance complaints](https://data.ct.gov/d/t64r-mt64) sent to the state of Connecticut (5,204), and New York's [311 phone calls](https://data.cityofnewyork.us/d/wewp-mm3p) (3.6 million). The year is 1 December 2025 to 29 November 2026.

The insurance file needs care. It has a row for every mix of company, reason and outcome, so one complaint can fill dozens of rows. I count each complaint once per reason. That makes 9,589 complaint and reason pairs, and those are what I sample as "tickets".

**City requests are not a support queue.** Neither are complaints to a regulator. Nobody asks 311 to reset a password. I used them because they're real, public, and labelled with a reason. What surprised me is that the first two have nothing in common and still land within a point of each other from 300 tickets up. Take the shape from here and get your own number from the stopping rule below.

You also won't meet every reason. 1,000 requests touched about 92 of the 193 types on average. The other 101 were about 2% of the volume.

I went looking for a published number first. The clearest I found is [Kromatic's guide](https://kromatic.com/real-startup-book/1-generative-market-research/data-mining/customer-support-analysis/): at least 500 interactions over 3 to 6 months, sampled evenly. AI does the sorting there, after you hand-read 50 to 100 to draft the categories. It doesn't say why 500. For mid-size label lists, my numbers say 500 is a good call and 100 is only a start.

## The answer moves with your labels

Same New York requests, same sample sizes, labelled at three levels:

^ Volume covered when only the label size changes. New York 311 requests, average of 1,000 random samples.
| Label | Example | How many exist | 100 read | 300 read | 1,000 read |
|---|---|---|---|---|---|
| Team | HPD, the housing department | 16 | 98% | 99.6% | 99.9% |
| Type | Heat/hot water | 193 | 79% | 92% | 98% |
| Type and detail | Heat/hot water, entire building | 1,198 | 59% | 76% | 89% |

So "how many tickets" has no answer until you pick a label size. My rule: **two tickets get different labels if the agent would have to do something different.** Another lookup, another policy, another person to hand over to. "Billing" is too broad, since a refund and a missing invoice need different work. "Refund for the blue one" is too fine.

## When to stop reading

Count the reasons you've seen exactly once. Divide by the tickets you've read. That's your guess for the volume you still haven't met.

Read 300 tickets, 24 reasons came up only once: 24 / 300 = 8%. About 8 in 100 future contacts are probably about something new to you. If one-offs keep turning up, there's more out there. The idea is called [Good-Turing](https://scikit.bio/docs/dev/generated/skbio.diversity.alpha.goods_coverage.html) and the 1953 paper behind it is about counting species. A contact reason behaves a lot like a rare beetle.

I could test it, because here I know the real answer. On random samples it's right on average. Any single guess wobbles: at 300 tickets it was off by about 2 points on the first two sets, at 100 by more than 4.

That wobble bites. If you keep checking and stop the first moment the guess touches 10%, you're stopping on a lucky streak. So I tried three ways of stopping, checking every 50 tickets from 100 on:

^ Goal: under 10% of volume unseen. 1,000 runs each. "Too early" means more than 10% was really still unseen at the stop.
| Stop when | City requests, 193 types | Insurance, 154 reasons | City requests, 1,198 details |
|---|---|---|---|
| One-offs hit 10% | 250 read, too early 36% of the time | 250 read, 36% | 1,150 read, 51% |
| One-offs hit 7% | 350 read, 7% | 350 read, 7% | 1,800 read, 0% |
| The script's cautious guess hits 10% | 350 read, 3% | 350 read, 2% | 1,450 read, 4% |

Tickets read is the median. **By hand, use 7%.** The cautious guess is the same count plus a [margin for luck](https://scikit.bio/docs/dev/generated/skbio.diversity.alpha.esty_ci.html), and the script works it out for you.

For under 5% unseen, the cautious version stopped at about 700 on the city types and 800 on the insurance reasons. With the 2,166 phone topics, getting under 10% took about 2,750. At that point I'd merge labels before I'd read more.

## One week can look finished when it isn't

Exporting last week is the easy thing to do. So I took the same number of tickets from a single week and scored them against the whole year.

^ 500 city requests or 100 insurance complaints, from the whole year or from one week. The guess is the one-off count from that same sample.
| Where the tickets came from | Really unseen | What the one-off count said |
|---|---|---|
| City requests, random over the year | 5% | 5% |
| City requests, average week | 8% | 4% |
| City requests, busiest week | **14%** | **4%** |
| Insurance, random over the year | 18% | 18% |
| Insurance, average week | 19% | 17% |
| Insurance, worst week | **24%** | **15%** |

The busiest city week started on 26 January. Heating and snow were 46% of it, against 10% of the year. You read about radiators for three days and feel like an expert.

It isn't only busy weeks. Every one of the 52 city weeks did worse than the random year. The average week covered 92% instead of 95%.

Insurance was much milder. 44 of the 51 weeks big enough to test did worse than the random year, but the average week lost less than 2 points. My guess is that city requests follow the weather and insurance complaints mostly don't. You can't tell which kind you have from one week, so take the year.

The stopping rule can't warn you. It only knows the pile you gave it, and it answers for that pile. Random over the year held up fine on what came next: 500 city requests from the year covered 96% of the following three weeks, and 500 insurance complaints covered 96%.

## The plan, no engineer needed

1. **Export a year** of tickets or calls, every channel the agent will handle. If your product changed a lot, start from the change.
2. **Shuffle.** Add a column of random numbers, turn it into fixed values, sort by it. Now the top of the sheet is a random sample.
3. **Read the first 100.** Write one main reason per ticket, in plain words. Read what the person wrote and ignore the old tag, which may be whatever was quickest to click.
4. **Merge twins.** "Late delivery" and "where's my order" may be one reason. Skip this and every spelling counts as a one-off, so you'll read far too long.
5. **Count the one-offs.** A pivot table on the reason column shows which ones have a count of 1.
6. **Stop at 7 or fewer per 100.** Above that, read the next 50 in the same shuffled order and count again.
7. **Past 1,000 and still going?** Your labels are too fine, or you're scoping several agents at once. Split it.
8. **Ask the team for the rare and expensive ones.** Random reading is bad at those, see below.
9. **Sort the reasons into three lists:** the agent handles it, the agent hands it over, the agent must never touch it. Anything not on a list goes to a person. You just measured that you'll need that path.

At two minutes a ticket, which is my assumption, 350 tickets is about 12 hours. Split it between two people and have both label the same first 50, so you find out early where you disagree.

### What random reading misses

A reason behind 1 in 500 contacts is absent from 300 random tickets 55% of the time, and from 1,000 tickets 14% of the time. That's fine for "do you ship to Norway". It's terrible for "someone is in danger" or "I'm calling my lawyer". Reading more is a slow way to find those. Your team already knows them, so ask, and put them on the list by hand.

## The script

[contact-reason-coverage.py](/notes/contact-reason-coverage.py) does steps 5 and 6. One file, nothing to install beyond Python, and your data stays on your machine.

```bash run it
python3 contact-reason-coverage.py tickets.csv --column reason
python3 contact-reason-coverage.py --demo
```

The demo uses made-up reasons:

```text start of the demo output
300 tickets, 60 different reasons

  read   reasons met   seen only once   volume still unseen (guess)
    50            25               16                         31.6%
   100            37               20                         20.4%
   200            52               22                         10.8%
   300            60               16                          5.3%

Best guess: 5.3% of your volume has a reason you haven't met. Cautious guess: 9.4%.
STOP. The cautious guess is under your 10% target.
```

After that it lists the one-offs, so you can spot twins you forgot to merge. `--target 5` makes it stricter.

## What this doesn't tell you

- **Meeting a reason isn't understanding it.** One refund ticket tells you refunds exist. Before you build that part, pull more of them. For picking tests, [grouping similar chats beat random picking](/notes/ai-agent-test-cases) when I tried it.
- **These labels came from a fixed list.** Yours start as free text, and two people will name things differently. That adds fake one-offs.
- **One reason per contact.** Real people ask about two things at once. The insurance complaints named 1.8 reasons each on average. Label the main one, and note how often there's a second.
- **The data has gaps.** 924 of the 6,128 insurance complaints had no reason and I dropped them. The city says its call log hasn't captured every call since March 2020.
- **A new product or policy resets it.** Three weeks ahead was fine here. I didn't test further.

To check me: [ticket-coverage-counts.csv](/notes/ticket-coverage-counts.csv) has the counts per reason and no individual records. [ticket-coverage-measure.py](/notes/ticket-coverage-measure.py) turns it into the numbers above, and its `--weeks` option does the week-by-week part. [ticket-coverage-counts.py](/notes/ticket-coverage-counts.py) fetches fresh counts. Both sites keep updating their data, so yours will differ a little.

## Quick answers

### Are 100 tickets enough to scope an AI agent?

For broad categories, yes. With 150 to 200 reasons, 100 random tickets covered about 79% to 82% of the volume, so roughly one contact in five or six would be about something you never saw. It's a good first sitting and a bad place to stop.

### Should I read the most recent tickets?

Only as part of a random pick across the year. In my test all 52 weeks of city requests did worse than a random sample of the same size, and so did 44 of 51 weeks of insurance complaints. If your product changed recently, start from the change and pick at random after it.

### Can I have an AI label all the tickets instead?

You can, and then the counting problem mostly goes away. You still need to know if the labels are right, so read a random few hundred yourself first and compare. I didn't test AI labelling here.

## Sources

- [NYC Open Data: 311 Service Requests from 2020 to Present](https://data.cityofnewyork.us/d/erm2-nwe9)
- [NYC Open Data: 311 Call Center Inquiry](https://data.cityofnewyork.us/d/wewp-mm3p)
- [Connecticut Open Data: Insurance Company Complaints, Resolutions, Status, and Recoveries](https://data.ct.gov/d/t64r-mt64)
- [scikit-bio docs: Good's coverage estimator, after Good (1953)](https://scikit.bio/docs/dev/generated/skbio.diversity.alpha.goods_coverage.html)
- [scikit-bio docs: Esty's confidence interval (1983)](https://scikit.bio/docs/dev/generated/skbio.diversity.alpha.esty_ci.html)
- [Kromatic, The Real Startup Book: Customer Support Analysis](https://kromatic.com/real-startup-book/1-generative-market-research/data-mining/customer-support-analysis/)
