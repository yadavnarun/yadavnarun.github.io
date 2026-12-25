---
name: How many eval runs you need
kind: Method
short: A bug that hits 3% of calls sails through 25 clean runs almost half the time. The maths, a small script, and when to stop.
metaTitle: How Many Eval Runs Do You Need for an AI Agent?
metaDesc: A 3% bug survives 25 clean runs 47% of the time. How to size agent evals, why repeats and temperature 0 don't help, and how to stop early. With script.
h1: 25 clean runs can hide a bug that hits 1 call in 10
published: 2026-12-23
updated: 2026-12-23
order: 2
group: Engineering
services: llm-application-development, ai-automation
related: agent-tests-that-pass-without-testing, ai-agent-test-cases, extraction-accuracy-fresh-samples, what-counts-as-resolved-ai-agent-same-logs, rag-ndcg-above-1-duplicate-chunks, how-many-ai-agent-conversations-to-review-each-week, ai-agent-acceptance-criteria-pass-mark-contract, ai-agent-got-worse-how-many-days-to-notice
---

If your agent breaks on 3% of calls, 25 test runs come back all green 47% of the time. You need 53 runs for an 80% chance of seeing that bug once, 99 runs for 95%, and about 1,500 runs of each version to show you halved it. So find out how often it fails in real use first. That number decides how many runs mean anything.

## The green sweep I used to trust

You change a prompt, run the broken case 25 times, get 25 passes and call it fixed. I've reported a zero like that myself. It feels careful, because 25 is way more than one.

The problem is what a clean sweep can rule out. If the bug hits at rate p, it stays hidden for all n runs with probability `(1 - p)^n`. Turn that around and you get the highest failure rate you can't rule out yet: `1 - 0.05^(1/n)`, at 95% confidence, one-sided.

^ What a sweep with zero failures tells you
| Clean runs | Rules out failure rates above | A 3% bug still hides |
|---|---|---|
| 5 | 45% | 86% of the time |
| 10 | 26% | 74% |
| 25 | 11% | 47% |
| 50 | 5.8% | 22% |
| 100 | 3.0% | 5% |
| 300 | 1.0% | 0.01% |

There's a shortcut you can do in your head, good from about 30 runs up. Zero failures in n runs rules out rates above about 3/n. Doctors have used [this rule of three](https://jamanetwork.com/journals/jama/article-abstract/385438) since at least 1983, for the same reason: a side effect nobody saw in 30 patients can still hit one in ten.

## Runs aren't always runs

The table assumes every run is a fresh draw. Run one prompt 25 times and it isn't. It's the same customer with the same problem, so the runs come out alike. You've learned a lot about one conversation and very little about the bug.

People blame temperature for this, me included. For agents that's wrong. A team ran [60,000 coding agent attempts](https://arxiv.org/abs/2602.07150) and the scores moved around just as much at temperature 0. It delays the point where two runs split. They still split.

How alike repeats are has been measured, and it depends on the job. The number is called the intraclass correlation: 0 means every run is a fresh draw, 1 means they're copies. For [customer-service voice agents](https://arxiv.org/abs/2605.13841) it was about 0.3 for whether the task got done. For [short coding problems](https://arxiv.org/abs/2606.00920) the middle model had 0.74. Here's what that does to a 3% bug and 25 runs:

^ Chance that 25 runs miss a 3% bug
| How the 25 runs are split | Fresh draws (0) | Like voice agents (0.3) | Like short code tasks (0.74) |
|---|---|---|---|
| 25 prompts, once each | 47% | 47% | 47% |
| 5 prompts, 5 times each | 47% | 63% | 79% |
| 1 prompt, 25 times | 47% | 83% | 94% |

New conversations never do worse than repeats, and usually do a lot better.

### Decide which question you're asking

"How does it do on these 50 cases?" and "how will it do on next month's calls?" need different error bars. The usual move is to throw all the runs in one pile and compute one range. In that coding study, the pile gave a range about twice too narrow for new problems and about twice too wide for the fixed set. Wrong both ways.

If you mean next month's calls, count conversations and not runs. If you mean these 50 cases, repeats do help. Miller's paper on [error bars for evals](https://arxiv.org/abs/2411.00640) has the formulas.

## Showing you made it better is much harder

Seeing a bug once is the cheap part. Proving that version B fails less than version A costs a lot more, because now you're comparing two noisy numbers.

^ Runs needed, by how often the bug really happens
| Failure rate | To see it once (80% / 95% chance) | To show you halved it, runs per version |
|---|---|---|
| 10% | 16 / 29 | 435 |
| 5% | 32 / 59 | 906 |
| 3% | 53 / 99 | 1,534 |
| 1% | 161 / 299 | 4,673 |

That's two-sided at 5% with 80% power. If you're about to say "we ran both 50 times and B won 48 to 46", look at that last column again.

### "Just run both on the same cases"

That's the usual advice, and I repeated it until I did the sum. Pairing helps because only the cases where the two versions disagree count. If the old one fails 12 that the new one passes, and the new one fails 6 that the old one passes, that looks like a win. The exact test (McNemar) gives p = 0.24. A coin does that all the time.

How much it saves depends on whether both versions trip over the same cases:

^ Cases needed to show 3% became 1.5%, each case run once on both versions
| Where the failures land | Cases | Total runs |
|---|---|---|
| No pairing, separate cases | 1,534 per version | 3,068 |
| Paired, failures land on unrelated cases | about 1,600 | about 3,250 |
| Paired, every new failure is also an old one | about 530 | about 1,050 |

So the best case saves two thirds, and the worst case saves nothing. Failures that strike at random sit near the worst case. Failures tied to certain conversations sit near the best one, and those are the same ones where repeats teach you little. Pair anyway, since it's never much worse. Just don't expect it to rescue 50 runs.

### Can I stop as soon as B is ahead?

Not with that test. If you check McNemar's p-value after every case and stop when it drops under 0.05, two *identical* versions that both fail 3% of the time get a false winner 13% of the time by 500 cases, and 32% by 5,000. If they both fail 10% of the time, it's already 22% by 500. I simulated it, and the [script](/notes/clean-run.py) does too.

There's a version you're allowed to look at whenever you like. It works like a bet. Start with 1 coin. Each time the two versions disagree, bet a third of what you have on B. If B isn't actually better, the chance of ever reaching 20 coins is at most 5%, however often you peek. Statisticians call this [anytime-valid testing](https://arxiv.org/abs/2210.01948), and [a paper from June](https://arxiv.org/abs/2606.08106) uses it to decide when an agent may keep a change to itself.

```python stop whenever you want
def b_beats_a(results, bet=1/3, alpha=0.05):
    wealth = 1.0                      # results: (a_passed, b_passed) per case
    for n, (a, b) in enumerate(results, 1):
        if a != b:
            wealth *= 1 + bet if b else 1 - bet
        if wealth >= 1 / alpha:
            return n                  # B is better, stop here
    return None                       # not shown. Doesn't mean equal
```

^ 3% down to 1.5%, checking after every case, 10,000 simulated comparisons
| Where the failures land | Half are done by | 80% are done by | Fixed size, no peeking |
|---|---|---|---|
| Unrelated cases | 923 cases | 1,737 | 1,303 |
| Every new failure is also an old one | 714 | 908 | 447 |

So it isn't magic. When you plan the size well, the fixed test is often cheaper. (Its numbers are lower here than in the table above because this one only asks "is B better", not "is there any difference".) What you're buying is the right to look. Pick the bet before you start, and use a fresh conversation for every case. The 12 against 6 from earlier gets you to 2.8 coins, by the way. You need 20.

### Two cheaper questions

1. **Did I fix these eight?** Got eight real conversations where it broke? Run them on the old version first. If it fails on most of them, you can see a fix in a handful of runs. That tells you those eight are fixed. It doesn't give you the new overall rate, or tell you what else you broke.
2. **Is this version bad or fine?** Pick "bad" (3%) and "fine" (0.5%) up front and use Wald's sequential test: after each run you check whether you can call it yet.

^ Sequential test, 3% against 0.5%, 20,000 simulated sessions each
| What's true | Runs before it stops, median | 90% are done by | Says "bad" |
|---|---|---|---|
| Bug is still there, 3% | 86 | 231 | 94.6% |
| Bug is halved, 1.5% | 188 | 473 | 52% |
| Bug is gone, 0.5% | 116 | 259 | 2.8% |

A fixed-size test with the same 5% error rates needs 257 runs every time, so stopping early usually saves more than half. Peeking is fine here because the limits were set for it. Peeking at a normal test after every run and stopping when it looks good is cheating.

Look at the middle row though. If the truth sits between your two numbers, the answer is a coin flip that takes longer.

It also needs a new conversation for every run. When I gave it 25 repeats per prompt, alike at 0.3, it caught the 3% bug 47% of the time and not 95%.

## The order I do it in now

1. **Get the rate from real traffic.** Count how many calls hit that step and how many went wrong. No count, no plan.
2. **Make the test fail first.** Run the old version until you've seen the bug at least once on this exact setup. If it never fails there, a pass on the new version says nothing. Different model, different prompt build, missing context: any of those can hide it.
3. **Pick n from the table,** using that rate. Write it down before running.
4. **Spread the runs over different conversations.** Do a small pilot with 2 or 3 repeats of each, so you know how noisy a single case is.
5. **Compare in pairs** and report the disagreements, both directions.
6. **Retest the winner.** If I try ten prompts and keep the best one, part of its lead is luck. It has to win again on cases I haven't used.
7. **Say what the result rules out.** "0 of 60, so we can rule out 5% and up" is a result. "Fixed" is a hope.

```python the whole idea in four functions
import math

def p_clean(rate, runs):             # chance the bug stays hidden
    return (1 - rate) ** runs

def upper_bound(runs):               # worst rate that still fits 0 failures
    return 1 - 0.05 ** (1 / runs)

def runs_to_see_one(rate, chance):   # runs to see it at least once
    return math.ceil(math.log(1 - chance) / math.log(1 - rate))

def mcnemar(only_old, only_new):     # exact p, disagreements only
    n, k = only_old + only_new, min(only_old, only_new)
    return min(1, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)
```

## When 5 runs is totally fine

- **The thing fails most of the time.** At a 60% failure rate, 5 runs miss it 1% of the time.
- **You're still iterating.** One run per case while you're editing. Do the sized run once, at the end.
- **Code enforces the rule.** If code blocks the banned tool or rejects the bad argument before it runs, test that code once. A check that only notices afterwards doesn't count, because the agent can still do it on 3% of calls.
- **A miss is cheap.** I'd size a refund bot and a haiku bot differently.

And if the rate is 0.1%, offline testing is the wrong tool. You'd need about 3,000 clean runs to rule it out. Catch it live with a check on every call, and make the failure harmless.

## Where these numbers are weak

- They assume the pass or fail label is right. If a model does the grading, its mistakes go straight into your failure rate. Label a small sample by hand and [correct for how often the judge is wrong](https://arxiv.org/abs/2511.21140).
- The "halved it" column uses the standard normal approximation. Worked out exactly, the 3% row has 81% power with that test and 77% with Fisher's stricter one, so it's close enough to plan with.
- The 0.3 and 0.74 are for overall pass or fail. I couldn't find anyone who measured it for one rare bug, so check yours. Don't read it off raw agreement: at 3%, even unrelated runs agree 94% of the time. Take prompts that have failed at least once and rerun each one 10 times. If they fail nearly always or never again, that tells you which column you're closer to.
- Your test set isn't your traffic. If you [picked the cases to cover many topics](/notes/ai-agent-test-cases), the failure rate on them isn't the rate your customers see. For that you need a plain random sample.

[clean-run.py](/notes/clean-run.py) prints every table here. Give it your own rate and run count: `python3 clean-run.py 0.03 25`.

## Quick answers

### How many times should I run each eval case?

Once per case if you have lots of cases, after a pilot of 2 or 3 repeats to see how noisy they are. If your suite is small and fixed, repeats are the only way to learn more from it.

### What about pass^k?

That's the chance that all k tries pass, and [tau-bench](https://arxiv.org/abs/2406.12045) made it popular. Measure it, don't calculate it. In the 60,000-run study one agent passed 34% of single tries and got 15.5% of tasks right five times out of five. If every try were a fresh draw, that would be 0.5%. Some tasks nearly always work and some never do.

### Does temperature 0 fix this?

Not for agents. In that study, scores moved around as much at temperature 0 as at normal settings, and sometimes more. Test at the temperature you ship.

### What do I tell my boss after a clean run?

What you can rule out. "We ran 60 fresh conversations with no failures. If it broke 5% of the time or more, we'd have seen it at least 95% of the time." Then say what a failure costs.

## Sources

- [Hanley and Lippman-Hand, If Nothing Goes Wrong, Is Everything All Right?, JAMA 1983](https://jamanetwork.com/journals/jama/article-abstract/385438)
- [Miller, Adding Error Bars to Evals, 2024](https://arxiv.org/abs/2411.00640)
- [Bjarnason et al., On Randomness in Agentic Evals, 2026](https://arxiv.org/abs/2602.07150)
- [EVA-Bench, evaluating voice agents end to end, 2026](https://arxiv.org/abs/2605.13841)
- [How Much Can Repeated Running Buy?, 2026](https://arxiv.org/abs/2606.00920)
- [Ramdas et al., Game-theoretic statistics and safe anytime-valid inference, 2023](https://arxiv.org/abs/2210.01948)
- [Yao et al., tau-bench, 2024](https://arxiv.org/abs/2406.12045)
- [Sequential probability ratio test](https://en.wikipedia.org/wiki/Sequential_probability_ratio_test)
