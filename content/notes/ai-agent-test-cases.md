---
name: Picking AI agent test cases
kind: Experiment
short: Random picks against HDBSCAN and k-means on 10,042 public chats. Grouping covers more topics. It's the wrong tool for measuring a failure rate.
metaTitle: AI Agent Test Cases: 3 Ways to Pick, Tested on 10K Chats
metaDesc: I compared random picks, HDBSCAN and k-means for choosing AI agent test cases from 10,042 chats. Which one to use depends on what you want to know.
h1: How to pick test cases for an AI agent from real conversations
published: 2026-12-23
updated: 2026-12-23
order: 11
group: Engineering
services: llm-application-development, voice-ai-agents, ai-automation
related: agent-tests-that-pass-without-testing, how-many-eval-runs, extraction-accuracy-fresh-samples, what-counts-as-resolved-ai-agent-same-logs, how-many-past-tickets-to-scope-ai-agent, legal-right-to-human-instead-of-ai-agent, ai-agent-acceptance-criteria-pass-mark-contract, ai-booking-agent-wrong-hour-timezone-clock-change, ai-agent-still-gives-old-answer-after-help-article-update, ai-agent-swaps-day-and-month-03-04-date-format
---

Group your past conversations by similarity, turn one from each group into a test, then add the rare, expensive cases by hand. I tried it on 10,042 public customer-service chats. With 100 tests, grouping covered 68 of 96 narrow issue types and random picking covered 53. On broader intents the lead shrank to 46 against 43, out of 56. But that's a set for finding bugs. If you want to know how often your agent fails, keep a second set, picked at random.

## Why I ran this

Every guide says "build your tests from real conversations". Fine, you have ten thousand of them. Which hundred? The usual answer is clustering, and I've built test sets that way myself without ever checking it against the lazy option: grab some at random and call it a test set. So I checked, on public data. I haven't found a published comparison on support chats like this one.

## The setup

- **Data:** [ABCD v1.1](https://github.com/asappresearch/abcd), 10,042 customer-service chats between people. Each one is labelled with the customer's issue.
- **Each round:** take 3,000 chats, pick 25, 50, 100 or 200 of them as tests, then count how many different issue types the picks cover. 100 rounds, averaged.
- **Random:** pick chats blindly.
- **HDBSCAN:** find dense groups of similar chats and take the most typical one from each. Fill what's left with chats that fit no group.
- **k-means:** ask for exactly as many groups as you want tests and take the most typical chat from each.

The labels were only used to score the picks. None of the methods got to see them.

## The results

^ Narrow issue types covered, out of 96. Average of 100 rounds.
| Tests | Random | HDBSCAN | k-means |
|---|---|---|---|
| 25 | 20.7 | 23.3 | 24.2 |
| 50 | 34.9 | 42.7 | 44.0 |
| 100 | 52.8 | 64.0 | 67.8 |
| 200 | 70.5 | 76.9 | 84.5 |

Narrow means a question about boots and the same kind of question about jackets count as two types. So I scored it again with those merged, close to the 55 intents in [the paper](https://arxiv.org/abs/2104.00783):

^ Broad issue types covered, out of 56. Same picks, scored again.
| Tests | Random | HDBSCAN | k-means |
|---|---|---|---|
| 25 | 19.6 | 20.3 | 22.2 |
| 50 | 31.4 | 31.2 | 35.1 |
| 100 | 43.4 | 43.2 | 45.9 |
| 200 | 51.1 | 51.1 | 51.5 |

Said another way: 100 k-means picks matched about 180 random picks on narrow types, and about 120 on broad ones.

## What I take from it

- **Real conversations matter more than clever picking.** 200 random chats already covered 51 of 56 broad intents. No tooling yet? Do that today.
- **k-means was better at covering topics.** You tell it how many tests you want and it spreads them out. HDBSCAN put three out of four chats in no group and found about 66 groups per round, so at 100 tests it ran out. I also used one setting and kept a fifth of its picks for the leftovers, so a tuned one might do better.
- **HDBSCAN is still good for looking around.** The dense groups show what people keep asking. The leftovers are where the weird ones hide.
- **Grouping follows wording.** My read on why the lead shrinks: chats that sound different get split up, even when the problem underneath is the same.
- **Nothing found everything.** The best 200 picks still missed 11 or 12 of the 96 narrow types. The rare ones you add by hand.

## The best picker depends on what you want to know

My test asked one question: how many topics do I touch? When I went through this year's papers, two of them asked different questions and got different winners.

^ What to use for what
| You want to | Pick by | What was measured |
|---|---|---|
| Touch every kind of request | k-means on the text | My test above: 68 topics against 53 for random, at 100 tests |
| Find failures early | Difficulty, or k-means groups | [Across ten agent benchmarks](https://arxiv.org/abs/2611.34617), letting a model guess which tasks look hard found failures in 53% of its picks on SWE-bench Verified. Random found 27% |
| Know the real failure rate | Random, or random within groups | In the same study, those hard picks got the score wrong by about 26 points. Random was off by 3, and spreading the picks over categories beat random on half of the benchmarks |

A team at Meta and Carnegie Mellon saw the last row in production. Over [574 real benchmark runs](https://arxiv.org/abs/2609.21267), from 200 questions up, their clustering picks tracked the full score worse than random ones. (They grouped questions by past results, not by text, so it isn't a rerun of my test.) What they shipped is simple: a fixed set of questions spread evenly from easy to hard. At 200 questions that was off by 1.4 points, random by 1.8 and clustering by 2.5.

This matters because a k-means set is lopsided on purpose. A topic that comes up once a month counts as much as one that comes up every hour. So if 6% of your picked tests fail, your customers aren't seeing 6%.

**Keep two sets:**

1. **The picked set** finds bugs and makes sure they stay fixed. Groups, disasters, every old bug.
2. **The random set** tells you the rate. A plain sample of recent traffic, swapped out regularly, no hand-picking. [How many you need](/notes/how-many-eval-runs) depends on how rare the failure is.

You can squeeze a score out of the picked set by weighting each test by how much traffic its group covers. The Meta team weighted theirs that way, and it was no better than random at 100 questions and worse from 150 up. So don't lean on it.

## Do it with your own conversations

1. Export past conversations and strip personal data first: names, phone numbers, card numbers.
2. Turn each one into a vector. The small model I used did 10,042 chats in about two seconds on my laptop.
3. Run k-means with as many groups as tests you're willing to maintain. 100 is a fine start.
4. Take the chat closest to the middle of each group. That's your draft test set.
5. Read them. Yes, all of them. Drop the duplicates and swap in better examples.
6. Add the expensive ones by hand: refunds, legal threats, angry customers, someone trying to trick the bot.
7. Every time something breaks in production, that conversation becomes a test too.
8. Once you have a few months of results, look at them again. A test that has never failed on any version is telling you very little, so run it less often. And try grouping your *failures*: two chats about the same topic can break for different reasons.

[pick-tests.py](/notes/pick-tests.py) does steps 2 to 4. It takes a file with one conversation per line and runs on your own machine.

## What goes into each test

^ One test, six fields. The examples are made up.
| Field | Example |
|---|---|
| What the customer says | Their real messages, up to the moment you care about |
| What must happen | Looks up the order before talking about a refund |
| What must never happen | Makes up a delivery date |
| Right tool, right inputs | `get_order` with the order number the customer gave |
| How it should end | Refund opened, or handed to a person with a summary |
| What the database should say after | One refund, for that order |

Why only up to that moment? Say the new agent asks a question the old one didn't. The next recorded message no longer answers it, and the test passes or fails for the wrong reason. So I'd replay the chat up to the turn that matters and check the next move. That covers the first four fields.

The last two need a whole conversation, and for that you need a simulated customer with a goal. Read a few of those chats before you trust them. In [a study with real people from four countries](https://arxiv.org/abs/2601.17087), changing which model plays the customer moved the agent's success rate by up to 9 points. The simulated ones were too hard on the agent in the hardest tasks and too easy in the medium ones.

## What this doesn't tell you

- These chats were collected for research, and the ten main topics show up about equally often. Real traffic is lopsided. When I skewed the mix so a few types dominated, k-means still won at 100 tests: 60.5 against 50.1 on narrow types.
- It's text. Phone calls add interruptions, silence and bad audio, and you need separate tests for those.
- I used a small embedding model. A bigger one from the same family landed within one issue type of these numbers. Feeding it only the customer's side made grouping worse: 57.6 at 100 tests, against 52.8 for random.
- Covering an issue type means you have a test that touches it. It doesn't prove the test catches the bug.

Want to check me? [test-picking-benchmark.py](/notes/test-picking-benchmark.py) reprints both result tables in about a minute.

## Quick answers

### How many test cases does an AI agent need?

For coverage, start around 100: in this data 100 grouped picks reached 82% of the broad intents and 200 reached 92%. Then add every production bug you fix. For measuring a failure rate it depends on the rate, and [it's usually more than you'd like](/notes/how-many-eval-runs).

### Can I get an LLM to write the test cases instead?

Use it for variations once you have real ones: other names, other amounts, a worse mood. Start from real conversations, because customers say things you and the LLM wouldn't think of.

### How often should I refresh the test set?

Rerun the grouping when something changes: a new product, a new market, a new script. If a new group shows up that no test covers, add one. Refresh the random set more often, because its whole job is to look like today's traffic.

## Sources

- [Chen et al., Action-Based Conversations Dataset, NAACL 2021](https://arxiv.org/abs/2104.00783)
- [Evaluating More with Less: black-box test selection for AI agents, 2026](https://arxiv.org/abs/2611.34617)
- [Efficient Benchmarking in Production, 2026](https://arxiv.org/abs/2609.21267)
- [Lost in Simulation, ACL 2026](https://arxiv.org/abs/2601.17087)
- [ABCD dataset, ASAPP Research (MIT licence)](https://github.com/asappresearch/abcd)
- [scikit-learn: HDBSCAN](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.HDBSCAN.html)
- [scikit-learn: KMeans](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.KMeans.html)
