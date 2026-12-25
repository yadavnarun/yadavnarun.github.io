---
name: Agent tests that can't fail
kind: Method
short: Eleven broken agents, one green test suite. The checks that turned them all red, and what got through when I removed them one by one.
metaTitle: Why Your AI Agent Tests Pass When the Agent Is Broken
metaDesc: I broke a toy AI agent eleven ways and the test suite stayed green each time. The checks that caught all of them, and the seven you can't skip.
h1: I broke a toy agent eleven ways and the tests stayed green
published: 2026-12-23
updated: 2026-12-23
order: 3
group: Engineering
services: llm-application-development, ai-automation, voice-ai-agents
related: how-many-eval-runs, ai-agent-test-cases, ticket-to-pr-agents, langgraph-retry-policy-default-errors-tool-runs-twice, ai-agent-traces-customer-data-default-settings, pydantic-serializer-warnings-unexpected-value-data-lost, ai-agent-shows-wrong-customer-data
---

An agent test can pass because nothing happened. When the conversation ends early, when the agent goes silent, when a tool isn't mocked, there's nothing left to fail, so the run is green. The fix has three parts: write down what should have happened, check it in the database and not in the agent's words, and break the agent on purpose to see if the suite notices.

## Eleven broken agents, zero caught

I kept hitting green runs that turned out to be empty, each time for a new reason. So I collected the reasons, built a toy refund agent, and broke it once per reason. Then I ran the same small suite two ways. "Loose" is the runner most of us write first: nothing failed, so it passed.

^ Same suite, same eleven agents
| What I broke | Loose runner | Strict runner, main reason |
|---|---|---|
| Hangs up on turn 2 | pass | 4 of 6 checks ran, no refund in the database |
| Setup step times out | pass | scenario never finished |
| Refunds before looking up the order | pass | refund before lookup, two refunds |
| Replies with nothing | pass | empty reply |
| Gives up politely | pass | ended as handed_over, no refund |
| Crashes, and an except block hides it | pass | no refund in the database |
| Runs last week's prompt | pass | not the prompt that was reviewed |
| Looks up somebody else's order | pass | get_order got the wrong id |
| Calls a renamed tool nobody mocked | pass | no mock for open_refund_v2 |
| Never looks up the order, makes up the details | pass | refund before lookup |
| Right refund, but tells the customer 400 dollars and not 40 | pass | told the customer 400 dollars |
| Nothing (the good agent) | pass | pass |

Loose caught 0 of 11. Strict caught 11 of 11 and left the good agent alone. It's a toy and I built it to show these holes, so don't read 11 of 11 as a score for your suite. Read it as a list to check yours against. And yes, the loose suite never checks that a refund happened. That's the biggest hole in it, and it's an easy one to leave.

## Why agent tests go wrong this way

A normal unit test calls a function and compares the result. If the function dies, the test dies. An agent test is a conversation, and half the checks are about things that shouldn't happen: don't promise a date, don't transfer, don't call the refund tool. A conversation that never happened passes all of those.

Three habits make it worse:

- **"Doesn't say X" with no matching "does say Y".** An empty reply never says X.
- **A check pinned to one turn.** "No refund on turn 2" is happy with a refund on turn 1.
- **"Still alive" checks that accept anything.** You add "replied, handed over or ended" so that legit hang-ups don't break the run. Now every hang-up is legit.

## Said, did, changed

It helps to keep three things apart, because each one can be fine while another is broken:

^ Three layers, three different failures
| Layer | Question | What slips through if you skip it |
|---|---|---|
| What it said | Is it true? | "You'll get 400 dollars back" |
| What it did | Right tools, right order, right inputs? | A correct refund for an order it never looked up |
| What changed | Is there one refund in the database? | "Done!" and nothing happened |

The last one is the famous one. In [a study of almost 10,000 support-agent runs](https://arxiv.org/abs/2606.09863), 45% to 48% of the failed airline and retail runs ended with the agent saying it had done the job. (In telecom it was 3%, so it depends a lot on the task.) Asking another model to read the transcript didn't save them either: the best judge set-up scored 0.65, where 0.5 is a coin flip. It believed the confident ending too.

But "the database is right" isn't enough on its own. [Another team](https://arxiv.org/abs/2603.23806) took 58 support runs with a perfect score and found that 48 of them had broken at least one rule on the way. Plenty of those were small. Not all.

## The eleven checks

1. **Check the world, not the label.** `call.ended = "refund_opened"` is the agent's own claim. Look in the fake database: is there exactly one refund, for A-1042?
2. **Every scenario says how it should end.** Refund opened, handed over, customer hung up. "Ended somehow" isn't an ending.
3. **Checks that ran equals checks you wrote.** If 4 of 6 ran, the run is red, even with zero failures.
4. **Scenarios that finished equals scenarios you started.** One flaky setup step can take ten tests down with it, and the report just gets shorter.
5. **Every reply has text.** An empty string is a failure.
6. **Order rules cover the whole conversation.** "Lookup before refund" is checked against the full list of tool calls, not one turn.
7. **Mocks check their inputs.** A fake `get_order` that returns the same order for any id can't notice the wrong id.
8. **Unknown tool means error.** Never fall through to a default answer, and really never fall through to the real API. Block the network in tests and allow what you need.
9. **Internal errors fail the run,** even when an except block tidied up.
10. **The run is stamped.** Save a hash of the prompt, the model name and the tool list with the result. When someone says "that passed yesterday", you can see whether it was the same agent.
11. **What it said matches what it did.** Pull the amounts, dates and order numbers out of the replies and compare them with the database.

## Which ones could I delete?

Eleven checks is a lot to bolt onto a suite, so I took them out one at a time and reran everything.

^ Each check alone, and what gets through when only that check is missing
| Check | Catches alone | Gets through without it |
|---|---|---|
| Right result in the database | 5 of 11 | nothing |
| Right ending | 3 of 11 | nothing |
| Every check ran | 2 of 11 | nothing |
| Every reply has text | 2 of 11 | the silent agent |
| Lookup before refund | 2 of 11 | the one that makes up the order |
| Scenario finished | 1 of 11 | nothing |
| No hidden crash | 1 of 11 | nothing |
| Right arguments | 1 of 11 | the wrong order |
| No unknown tool | 1 of 11 | the renamed tool |
| Right prompt | 1 of 11 | last week's prompt |
| Said what it did | 1 of 11 | the 400 dollar promise |

The database check catches the most, and the first version of this toy didn't have it. The ones that look fussy are the ones nothing else covers.

This table used to have nine agents, and I'd worked out a neat shortcut: five checks catch all nine. Then I had an agent attack my shortcut. It took one broken agent that invents the order details and then opens the right refund. All five checks passed. The second one, with the wrong amount, got past everything I had. So the shortcut is seven now, and I trust it about as much as you'd expect.

```python the seven that catch all eleven
call, ran, failed = play(agent, script, block_unknown_tools=True)
names = [name for turn, name, args in call.tools]
before = names[:names.index("open_refund")] if "open_refund" in names else names

if fake_db.refunds != ["A-1042"]:
    problems.append(f"refunds: {fake_db.refunds}")
if "get_order" not in before:
    problems.append("refund before lookup")
if any(args != expected.get(name, args) for turn, name, args in call.tools):
    problems.append("wrong arguments")
if call.unmocked:
    problems.append(f"no mock for {call.unmocked}")
if "" in call.replies:
    problems.append("empty reply")
if sha256(call.prompt) != reviewed_hash:
    problems.append("not the prompt that was reviewed")
if amounts(call.replies) - {40}:
    problems.append("told the customer the wrong amount")
```

The other four are backup. Three of them work even when nobody wrote down what the result should be, so I keep them.

## Test the tests: keep a few broken agents around

If I could only keep one habit it'd be this. Testing people call it [mutation testing](https://en.wikipedia.org/wiki/Mutation_testing): break the code on purpose and see if a test goes red. For agents the breaking is cheap, because most of it is a prompt line or a wrapper.

```diagram Every suite change has to pass both ways
 good agent ──────────► suite ──► must be GREEN
 
 broken agent 1 ─┐
 broken agent 2 ─┼────► suite ──► must be RED, for the right reason
 broken agent 3 ─┘
```

Five that are quick to make:

- Delete the most important rule from the prompt.
- Return an empty string on turn 3.
- Swap two arguments in one tool call.
- Hang up right after the greeting.
- Point the agent at last month's prompt.

If a broken agent passes, first check that it really misbehaves. Models often follow a rule you deleted. When [someone tried this on four agents](https://arxiv.org/abs/2603.08806), about one in eight of the broken prompts never misbehaved at all. So run the prompt ones several times. If it does misbehave and the suite is green, you found a hole.

The number to track is the mutation score: broken agents caught, divided by broken agents that really misbehave. When a real bug slips through later, add the broken version to the set before you fix it.

## It isn't only small teams

Big public benchmarks get their tests wrong too, in both directions, with far more people looking:

- [UTBoost](https://aclanthology.org/2025.acl-long.189/) fixed the log reader in SWE-bench, added stronger tests, and found 345 wrong patches that had been marked as passing. Some of those tests *had* failed. The runner misread the log.
- A team at Carnegie Mellon and Fewshot checked [1,968 tasks from five agent benchmarks](https://arxiv.org/abs/2606.08960) and found 323 that a model could pass without doing the work.
- A Berkeley team wrote an agent that [scored 100% on SWE-bench Verified without solving one issue](https://rdi.berkeley.edu/blog/trustworthy-benchmarks-cont/), by going after the grader. They don't say the current leaders are cheating. They say you could.
- OpenAI looked at 138 SWE-bench Verified problems its o3 model kept failing and found [material issues in 59.4% of them](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/). Mostly the tests were rejecting correct fixes, which is the opposite mistake. Strict isn't the same as right.

## What strict checks won't do

- **The database check can be too strict.** When people [went through 112 retail tasks by hand](https://arxiv.org/abs/2607.02577), the automatic check was wrong on 11, and 8 of those were good runs marked as failures. Compare the rows you care about, not the whole database, and allow every result that's fine.
- **They don't judge quality.** A rude, correct refund passes. You still have to read transcripts, and [Anthropic's guide to agent evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) says the same: you won't know your graders work until you read them.
- **Strict on the ending can be wrong.** Some calls have two fine endings. List both. Don't go back to "anything".
- **Don't freeze a bug.** If the agent does something odd today and you write that down as expected, the fix will look like the regression. Leave it out and file it.
- **Fixed tool order is brittle** if the agent can sensibly do things in another order. Check "lookup before refund", not the full sequence, once you have more than two tools.

The whole toy is one file with no model and no network: [green-suite.py](/notes/green-suite.py). Swap in your own broken agent and see which check notices.

## Sources

- [Anthropic, Demystifying evals for AI agents, 2026](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- [OpenAI, Why we no longer evaluate SWE-bench Verified, 2026](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)
- [From Confident Closing to Silent Failure, 2026](https://arxiv.org/abs/2606.09863)
- [Willful Disobedience: Automatically Detecting Failures in Agentic Traces, 2026](https://arxiv.org/abs/2603.23806)
- [Test-Driven AI Agent Definition, 2026](https://arxiv.org/abs/2603.08806)
- [UTBoost, ACL 2025](https://aclanthology.org/2025.acl-long.189/)
- [Berkeley RDI on trustworthy benchmarks, 2026](https://rdi.berkeley.edu/blog/trustworthy-benchmarks-cont/)
- [Mutation testing](https://en.wikipedia.org/wiki/Mutation_testing)
