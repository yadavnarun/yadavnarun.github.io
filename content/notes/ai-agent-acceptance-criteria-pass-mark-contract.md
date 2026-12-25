---
name: The pass mark in an AI agent contract
kind: Method
short: A pass mark of 95 out of 100 lets an 8% failure agent through 18% of the time and fails a true 95% agent 38% of the time. Better numbers, a calculator and clause wording.
metaTitle: AI Agent Acceptance Criteria: Pass Mark and Test Size
metaDesc: What pass mark to put in an AI agent contract, how often a bad agent passes anyway, and how often a good one fails. Exact tables, calculator and clause.
h1: What pass mark should go in an AI agent contract?
published: 2026-12-26
updated: 2026-12-26
order: 53
group: Engineering
services: ai-automation, architecture-review, voice-ai-agents
related: how-many-eval-runs, what-counts-as-resolved-ai-agent-same-logs, ai-agent-test-cases, ai-agent-rollout-how-long-at-5-percent, 98-percent-field-accuracy-how-many-documents-need-review, does-ai-agent-reply-count-as-first-response-time
---

Write down two failure rates, one you'd accept and one you'd refuse, and put the pass mark between them. For 5% and 10%, test 298 different cases and allow 21 failures, which is 93%. Then a bad agent passes 4.9% of the time and a good one fails 4.6% of the time. "95 out of 100" passes an agent that really fails 8% of the time 18% of the time.

## What common clauses let through

Pick the clause closest to yours and read across. The top row is how often the agent really fails, which nobody in the room knows.

^ Chance that the agent passes. Exact binomial, different random cases, each run once.
| Clause | Really fails 2% | 5% | 8% | 10% | 15% |
|---|---|---|---|---|---|
| 20 cases, 1 failure allowed | 94.0% | 73.6% | 51.7% | 39.2% | 17.6% |
| 50 cases, 2 allowed | 92.2% | 54.1% | 22.6% | 11.2% | 1.4% |
| 100 cases, 2 allowed | 67.7% | 11.8% | 1.1% | 0.2% | under 0.1% |
| **100 cases, 5 allowed** | 98.5% | **61.6%** | **18.0%** | 5.8% | 0.2% |
| 200 cases, 10 allowed | 99.7% | 58.3% | 6.9% | 0.8% | under 0.1% |
| 400 cases, 20 allowed | over 99.9% | 55.9% | 1.3% | under 0.1% | under 0.1% |
| 100 cases, 10 allowed | over 99.9% | 98.9% | 82.4% | 58.3% | 9.9% |

Look at the 5% column. If you want a 95% agent and write "95%" as the pass mark, an agent that is exactly that good fails about 4 times in 10. Going from 100 to 400 cases doesn't fix it. More cases make the test better at telling 5% from 8%. They can't help an agent sitting right on the line.

So the number you want and the number you write shouldn't be the same number.

## Pick two rates, get the test

Factories have done this for decades. NIST's handbook calls the two mistakes [producer's risk and consumer's risk](https://itl.nist.gov/div898/handbook/pmc/section2/pmc22.htm), and says typical values run from 1% to 20%. I'll call them builder's risk (a good agent fails) and buyer's risk (a bad one passes).

^ Smallest test that keeps both risks under the limit
| You'd accept | You'd refuse | Both risks at most 5% | Both risks at most 10% |
|---|---|---|---|
| 1% failures | 5% | 181 cases, 4 allowed | 105 cases, 2 allowed |
| 2% | 5% | 386 cases, 12 allowed | 258 cases, 8 allowed |
| 2% | 10% | 89 cases, 4 allowed | 52 cases, 2 allowed |
| 5% | 10% | 298 cases, 21 allowed | 187 cases, 13 allowed |
| 5% | 15% | 93 cases, 8 allowed | 60 cases, 5 allowed |
| 10% | 20% | 135 cases, 19 allowed | 86 cases, 12 allowed |

The gap is what costs you. An agent between your two rates can go either way, so both sides should know that before the test starts.

Get the two rates from what a failure costs you and how often your current process fails. I can't pick them for you, and I'd be suspicious of anyone who does it without asking.

[agent-pass-mark.py](/notes/agent-pass-mark.py) does this for any pair. One file, plain Python.

```bash run it
python3 agent-pass-mark.py plan --fine 5% --bad 10%
python3 agent-pass-mark.py risk --cases 100 --allowed 5
```

```text output of the first one
Test 298 different cases. Pass = at most 21 failures (277 of 298 right, 93.0%).
  Fine agent (5% failures) fails anyway:  4.6%
  Bad agent (10% failures) passes anyway:  4.9%
```

I checked it against exact fractions, against [NIST's printed table](https://itl.nist.gov/div898/handbook/pmc/section2/pmc232.htm) for 52 cases with 3 allowed (within 0.001), and against 20,000 simulated tests for each of 16 combinations. The biggest gap in the simulation was 0.6 points.

## How the same clause gets weaker

All of those numbers assume different cases, picked at random, run once, never seen by the builder. Break one of those and the clause still reads the same.

```bars Chance that an agent failing 10% of the time passes "100 results, at most 5 failures". Made-up agents.
Done properly | 5.8 | 5.8%
20 cases run 5 times each | 15.5 | 15.5%
5 tries, new cases each time | 25.7 | 25.7%
Builder has seen half the cases | 61.6 | 61.6%
Failed cases get one rerun | 83.4 | 83.4%
```

[agent-pass-mark-mistakes.py](/notes/agent-pass-mark-mistakes.py) prints all of these and more. Bars two and five use a setting where repeats of one case are 0.3 alike, on a scale from 0 (fresh draw) to 1 (copies). A [voice agent benchmark](https://arxiv.org/html/2605.13841) measured 0.27 to 0.31 for task completion. Yours may differ.

### Running the same cases several times

20 cases run 5 times gives 100 results and only 20 customers.

^ "100 results, at most 5 failures", by how the 100 are made up. Exact, and confirmed by simulation.
| How | Bad agent (10%) passes, 0.3 alike | 0.7 alike | Good agent (2%) fails, 0.3 alike | 0.7 alike |
|---|---|---|---|---|
| 100 cases, once | 5.8% | 5.8% | 1.5% | 1.5% |
| 20 cases, 5 times | 15.5% | 24.2% | 7.0% | 9.5% |
| 10 cases, 10 times | 23.9% | 34.1% | 11.2% | 16.6% |

Both sides lose, so this one should be easy to agree on. Count cases, not runs.

You may also see "[36 of 40 scenarios pass on all three runs](https://www.retellai.com/learn/ai-voice-agent-rfp-template)", which Retell gives as an example of wording and not as a standard. That's a fair rule and it asks for something stricter: being right three times in a row. An agent that fails 5% of single runs passes it 31% of the time if repeats are unrelated and 56% at 0.3 alike. Use it if consistency is what you're buying, and set the number for that.

### Trying again until it passes

With new cases every time, a 10% agent that nobody improved gets through within five tries 25.7% of the time. For an 8% agent it's 62.9%.

Rerunning only the failed cases is far worse. It sounds reasonable ("those three were flaky") and one round of it takes the bad agent from 5.8% to 83.4%. Even at 0.7 alike it's 25.4%. The passes never get a second chance to fail.

A second attempt is still fair, as long as you plan for it. `--attempts 2` gives 218 cases, 13 allowed, new cases for the second try. Over both tries, a 5% agent ends up failing 4.2% of the time and a 10% agent gets through 4.8% of the time.

### The builder has seen the cases

Say the builder fixed exactly the cases they saw and nothing else. That's the worst case on purpose. Seen a quarter of them: a 10% agent passes 22.7% of the time. Half: 61.6%. Three quarters: 96.7%.

No cheating needed. Fixing the examples you were given is what builders do. The US government's [April 2025 memo on buying AI](https://www.whitehouse.gov/wp-content/uploads/2025/02/M-25-22-Driving-Efficient-Acquisition-of-Artificial-Intelligence-in-Government.pdf) says data for independent evaluations "should not be accessible to the vendor". Give the builder a separate practice set of the same kind.

### One average hiding a broken group

Suppose every caller who wants to change a booking gets a wrong answer, and everything else fails 1% of the time. If 4 of the 100 cases are booking changes, the agent passes 75% of the time. If it's 3, it's 93%.

So give each important group its own cases and its own limit. Don't make that limit zero:

^ Ten groups, 20 cases each, a separate limit per group
| Allowed per group | Agent failing 2% everywhere clears all ten | Agent failing 5% clears all ten | One group failing 30% slips through | One group failing 50% |
|---|---|---|---|---|
| 0 | 1.8% | under 0.1% | 0.1% | under 0.1% |
| 1 | 53.9% | 4.7% | 0.8% | under 0.1% |
| 2 | 93.2% | 45.6% | 3.5% | under 0.1% |
| 3 | 99.4% | 85.2% | 10.7% | 0.1% |

Every extra gate is one more way for a good agent to fail. Pick the few groups that matter.

### Things that must never happen

"Zero failures in 100 cases" sounds strict. An agent that does the terrible thing 1% of the time passes it 36.6% of the time. You need 299 clean cases to get that under 5%, and then an agent that does it once in 1,000 fails the test 26% of the time.

So don't leave it to a pass mark. Have code block the action, test the block, and keep a separate list of cases that try to trigger it. Repeats are fine on that list, because you're hunting for one failure and not measuring a rate. One hit means no sign-off.

## Clause wording to take to your lawyer

This is an engineer's draft. **It isn't legal advice**, and it doesn't cover liability, payment law or what your lawyer will spot in ten seconds. The numbers fit "accept 5%, refuse 10%, two attempts". Change the brackets with the calculator.

```text acceptance-clause-draft.txt
1. Failure. A case fails if anything on the failure list in Schedule A happens.
   [Name] marks every case. A second person marks [all failures and 50 randomly
   chosen passes]. Disagreements go to [name] before the total is known.

2. Cases. The Buyer picks [218] different cases at random from [real
   conversations between dates]. Each case is run once and counts once.

3. Pass mark. The agent passes if at most [13] of the [218] cases fail.

4. Unseen. The Builder gets a separate practice set. The Builder doesn't see the
   test cases, or anything drawn from them, before the attempt is finished.

5. Attempts. At most [2]. Each attempt uses a full new set of cases picked the
   same way. Failed cases aren't rerun on their own. If the test equipment
   breaks, the case is replaced only if both sides agree before it is marked.

6. Groups. Each group in Schedule B also gets [20] cases of its own, with at
   most [3] failures. These don't count towards clause 3.

7. Never events. Actions in Schedule C are blocked by software and tested
   separately. If one happens during an attempt, that attempt is failed.

8. Version. The test runs on the exact setup that goes live: model, prompts,
   tools and documents. Both sides record it. After a change to any of them,
   [the test is repeated / a smaller test in Schedule D is run].

9. After the last failed attempt, the Buyer may [end the contract / pay a
   reduced price of X / agree a new test in writing].
```

I ran the numbers on clauses 3, 5 and 6 together. With five groups, and the agent failing equally often in each, a 5% agent fails both attempts 7.1% of the time, up from 4.2%. A 10% agent gets through 2.4% of the time. If the builder thinks 7% is too much, that's a fair thing to argue about, and now you can argue with a number.

Clause 1 needs a real definition behind it. For support agents, [what counts as resolved](/notes/what-counts-as-resolved-ai-agent-same-logs) moves the score a lot before anyone picks a pass mark.

## What this leaves out

- **Wrong marking.** If the person or model marking misses 1 failure in 5, a 10% agent passes the 298-case test 32% of the time, not 4.9%.
- **Your cases against your traffic.** The rate you test is the rate on the cases you picked. Random picks from real conversations tell you about real conversations. Hard cases [chosen by hand](/notes/ai-agent-test-cases) belong on their own list.
- **Life after sign-off.** This is one decision on one day. For finding bugs or comparing two versions, use [how many eval runs you need](/notes/how-many-eval-runs).
- **My agents are made up.** The maths is exact, but how alike your repeats are is something only your agent can tell you.

## Who already covers part of this

I read what comes up for this question. [SFAI Labs](https://sfailabs.com/guides/the-eval-bound-sow-what-to-look-for-in-your-contract) has good contract framing: a frozen set, a mark per capability, testing before payment. [Tian Pan](https://tianpan.co/blog/2026/07/02/acceptance-sampling-for-agent-output-manufacturing-qa) explains factory sampling for agent output. [Wavect](https://wavect.io/blog/ai-mvp-scope-template/) has a scope template, margins by test size, and a real test where one small model scored between 17 and 24 out of 50 on the same cases. I didn't find one that gives both risks for a clause, so that's what I added.

Not everyone has a number yet. Philadelphia's [chatbot Q&A for vendors](https://www.phila.gov/media/20261211123537/ai-chatbot-rfi-vendor-q-and-a-121126.pdf) from December 2026 says the City "will build a test question set and set the accuracy threshold before go-live". Buyer builds the set, and the mark is fixed before launch. I'd copy both.

## Quick answers

### What is a good pass mark for an AI agent?

There's no universal one. If you'd accept 5% failures and refuse 10%, it's 93% on 298 different cases. If you'd accept 2% and refuse 10%, it's 95.5% on 89 cases. The mark means nothing without the test size next to it.

### How many test cases do I need for acceptance testing?

It depends on the gap between the failure rate you'd accept and the one you'd refuse. With both risks at 5%, telling 5% from 15% takes 93 cases, 5% from 10% takes 298, and 2% from 5% takes 386.

### Can the vendor run the acceptance test?

They can host the agent. You should pick the cases, send them in yourself, keep them private until the attempt is over, and have someone on your side mark the results or check the marking.

### Should the contract say 100% accuracy?

Only for actions that code can block. For anything the model decides, an agent that fails once in 100 cases still passes a clean run of 100 with a 36.6% chance, and a very good one can fail on bad luck.

## Sources

- [NIST/SEMATECH handbook: lot acceptance sampling terms, producer's and consumer's risk](https://itl.nist.gov/div898/handbook/pmc/section2/pmc22.htm)
- [NIST/SEMATECH handbook: choosing a sampling plan with a given OC curve](https://itl.nist.gov/div898/handbook/pmc/section2/pmc232.htm)
- [OMB memo M-25-22, Driving Efficient Acquisition of Artificial Intelligence in Government, 3 April 2025](https://www.whitehouse.gov/wp-content/uploads/2025/02/M-25-22-Driving-Efficient-Acquisition-of-Artificial-Intelligence-in-Government.pdf)
- [EVA-Bench, evaluating voice agents end to end, v3, 2026](https://arxiv.org/html/2605.13841)
- [City of Philadelphia: AI chatbot RFI, vendor questions and answers, December 2026](https://www.phila.gov/media/20261211123537/ai-chatbot-rfi-vendor-q-and-a-121126.pdf)
- [Retell AI: voice agent RFP template and pilot scorecard](https://www.retellai.com/learn/ai-voice-agent-rfp-template)
- [SFAI Labs: the eval-bound SOW, 17 July 2026](https://sfailabs.com/guides/the-eval-bound-sow-what-to-look-for-in-your-contract)
- [Tian Pan: acceptance sampling for agent output, 2 July 2026](https://tianpan.co/blog/2026/07/02/acceptance-sampling-for-agent-output-manufacturing-qa)
- [Wavect: AI MVP scope template, reviewed 30 November 2026](https://wavect.io/blog/ai-mvp-scope-template/)
