---
name: When nobody answers the approval
kind: Experiment
short: Your agent asks a person, and the person is on holiday. What 17 approval features say happens next, what three agent SDKs did in my test, and a small approval desk where silence means no.
metaTitle: What If Nobody Approves the AI Agent's Action?
metaDesc: Some tools wait for ever, some fail, some go ahead without a yes. 17 approval features from official docs, three SDKs tested, and a tested expiry wrapper.
h1: What happens if nobody approves the AI agent's action: does it wait, expire or go ahead?
published: 2026-12-26
updated: 2026-12-26
order: 88
group: Engineering
services: ai-automation, architecture-review
related: agent-tool-approval-unlisted-tools-run, human-checks-every-ai-answer-time-saved-mistakes-missed, undo-ai-agent-changes-crm-records-restore-window, ai-agent-overwrote-colleague-change-crm-last-write-wins
---

It depends on the tool, and some go ahead. By default, HiveMQ's supervised agents act after 5 minutes of silence, HubSpot's blocking workflow action moves on after a week, Power Automate fails after 28 or 30 days, and n8n waits until the year 3000. A saved pause in LangGraph, the OpenAI Agents SDK or Pydantic AI has no time limit by default. In my test, a yes given 90 days later still ran the refund.

## What each tool says

^ Every row is read, not tested. Official pages and source code, opened on 26 December 2026. Alphabetical, no ranking. No statement means I found none on the pages I opened.
| Tool and feature | How long it waits | When time is up | A click after that | Default stated? |
|---|---|---|---|---|
| Cloudflare Agents, `waitForApproval` | [24 hours](https://developers.cloudflare.com/agents/concepts/agentic-patterns/human-in-the-loop/index.md), up to 365 days | Throws an error. "If you do not catch the error, the workflow fails." | No statement | Yes |
| Elastic Workflows, `waitForApproval` | [24 hours](https://www.elastic.co/docs/explore-analyze/workflows/steps/wait-for-approval), or your own timeout. Older versions differ | "the step fails" | [External links](https://www.elastic.co/docs/explore-analyze/workflows/authoring-techniques/human-in-the-loop) stop working | Yes |
| HITL Platform, review step (usable from Make, n8n, Zapier) | A deadline [you set](https://docs.hitl.sh/responses/types) | Your default answer is used. Without one, the run ends as [`timed_out`](https://docs.hitl.sh/concepts/executions) | No statement | No |
| HiveMQ agents, Controlled lane | [5 minutes](https://docs.hivemq.com/hivemq-platform/act/set-human-oversight.html) | "the agent does not run the action". But the built-in fallback for all lanes is Continue, and the page says to set `reject` | No statement | Yes |
| HiveMQ agents, Supervised lane | [5 minutes](https://docs.hivemq.com/hivemq-platform/act/set-human-oversight.html) | **Runs** "as if a person approved it", unless you change the setting | No statement. [Another page](https://docs.hivemq.com/hivemq-platform/act/respond-to-feedback.html) says it ran before you were asked | Yes |
| HubSpot, custom workflow action that blocks | [1 week](https://developers.hubspot.com/docs/api-reference/latest/automation/workflow-actions/custom-action-reference), or your own time | **Goes on.** The next actions run "even if the blocked action is not completed" | No statement | Yes |
| HubSpot, quote approvals | No statement of a limit | With all approvers required, the quote ["can't proceed"](https://knowledge.hubspot.com/quotes/set-up-quote-approvals) without each one | No stated end to be late for | No |
| Make, Human in the Loop app | [No statement](https://apps.make.com/human-in-the-loop-enterprise). Enterprise only, closed beta | No statement | No statement | No |
| Microsoft Copilot Studio, computer use | Until the time in the [request email](https://learn.microsoft.com/en-us/microsoft-copilot-studio/human-supervision-computer-use). No statement of its length | "automatically stops" | No statement | No |
| Microsoft Power Automate, Approvals | [28 days](https://learn.microsoft.com/en-us/power-automate/approvals-known-issues) on one page, [30 for the whole run](https://learn.microsoft.com/en-us/power-automate/limits-and-config) on another | "that flow fails" | The request is still in the action center, but no flow waits for it | Yes |
| n8n, Send and Wait and human review for tools | Docs: an optional [Limit Wait Time](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-langchain.chat). Source: [no limit](https://github.com/n8n-io/n8n/blob/n8n%403.8.2/packages/nodes-base/utils/sendAndWait/configureWaitTillDate.util.ts) until you set one | The workflow resumes. An agent's tool [doesn't run](https://github.com/n8n-io/n8n/blob/n8n%403.8.2/packages/%40n8n/nodes-langchain/utils/agent-execution/processHitlResponses.ts) (source) | No statement for this case | Only in the source |
| Slack Workflow Builder, button in a step | ["won’t proceed until someone clicks"](https://slack.com/help/articles/17542172840595-Build-a-workflow--Create-a-workflow-in-Slack) | You can set a date that disables the button. No statement on what the run does then | Not after that date | Yes |
| Workato, Assign task to user (agents) | A time you pick, [30 days at most](https://docs.workato.com/en/agentic/agent-studio/workato-genie-connector/actions/assign-task-to-user) | The recipe **goes on**, with the task marked expired | No statement | No |
| Zapier Agents, approval in the instructions | [No statement](https://help.zapier.com/hc/en-us/articles/41776074420493) | No statement | No statement | No |
| Zapier, Human in the Loop | A time [you enter](https://help.zapier.com/hc/en-us/articles/38731463206029), from 1 minute up | You choose: "Skip and continue" or "End run" | No statement | No |
| Zapier, Slack app's Request Approval | [30 days](https://help.zapier.com/hc/en-us/articles/35891060646413) | The request expires. No statement on the later steps | No statement | Yes |
| Zapier, Zaps in code, `createCallback` | [For ever](https://github.com/zapier/zapier-durable#ctxcreatecallback), unless you set `timeoutSeconds` | Your code gets `expired` and decides | "cannot flip it back" | Yes |

[Download the table as CSV](/notes/approval-timeout-table.csv). It has the exact quotes, every source and the page dates where one was shown.

## Four places where silence looks like a yes

- **HiveMQ's safe lane isn't the default.** "By default, a new agent executes every action immediately and requests no approval." If you switch to Supervised, the built-in timeout action is Continue. Controlled is the lane that should block, but the same page lists Continue as the fallback for every lane and tells you to set `reject` for controlled actions. So set it yourself. Its two pages also disagree on whether a supervised action waits at all, so test yours with something harmless.
- **Zapier paints it green.** With "Skip and continue", a step that timed out gets the status [`Success`](https://help.zapier.com/hc/en-us/articles/38838306755981), same as an approved one. Zapier's own tip is to filter on the Decision field being `approved`. Do that.
- **Continuing tools need a check behind the approval.** Workato tells you to add an [expired branch](https://docs.workato.com/en/agentic/agent-studio/business-approvals.html) that doesn't write anything. In n8n, the Slack node [passes on its own input](https://github.com/n8n-io/n8n/blob/n8n%403.8.2/packages/nodes-base/nodes/Slack/V2/SlackV2.node.ts) after the time limit, so I'd expect no `approved` field at all. Check for "approved is true". A check for "not rejected" lets silence through. Two approvals in a row need more: from the source, a second one that times out passes on the first one's `approved: true`. Remove that field in between.
- **Power Automate leaves the button up.** The request is still there on day 35, and no flow is listening. If you need longer waits, Microsoft describes [two flows](https://learn.microsoft.com/en-us/power-automate/modern-approvals), one that asks and one that acts on answers. Then a very late yes does work, so you want the check further down.

## Three SDKs, one yes, 90 days late

I built a fake shop with one tool, `refund_order`, and a fake model that always asks for the same refund. All of it is made up and runs on 127.0.0.1. One process pauses for approval, saves its state and ends. I move the dates in that saved state back 90 days. Meanwhile "support" refunds the order by hand. Then a new process loads the state and says yes.

^ langgraph 1.3.6, openai-agents 0.30.0, pydantic-ai-slim 2.84.0, on 26 December 2026. Five runs, same result.
| What I did | LangGraph | OpenAI Agents | Pydantic AI |
|---|---|---|---|
| Yes after 90 days, order already refunded | refund sent | refund sent | refund sent |
| With which arguments | the old ones | the old ones | the old ones |
| Model calls before the refund | 0 | 0 | 0 |
| Total refunded on an order of 40 | 80 | 80 | 80 |
| Two yeses at the same moment | 2 refunds | 2 refunds | 2 refunds |
| A second yes after the first has finished | no new refund | 2 refunds | 2 refunds |

The zero matters most to me. You might hope the agent wakes up, looks around and notices the order is settled. It doesn't get a turn. The tool runs first, and the model hears about it afterwards.

This isn't a bug. LangGraph's docs say it ["waits indefinitely"](https://docs.langchain.com/oss/python/langgraph/interrupts) until you resume. If you deploy on LangSmith, you can switch on [a TTL](https://docs.langchain.com/langsmith/configure-ttl) that deletes old threads. I didn't test that. The pause saved by OpenAI Agents had no date in it at all, so nothing in it could tell you how old the question is. And OpenAI's docs say it's your job to make sure [a request can't resume twice](https://github.com/openai/openai-agents-python/blob/v0.30.0/docs/human_in_the_loop.md).

Pydantic AI has one exception. If the run waits for the answer instead of ending, [`HandleDeferredToolCalls`](https://pydantic.dev/docs/ai/capabilities/handle-deferred-tool-calls/) takes a `timeout`. It's off by default. I ran it inside one process, set half a second and didn't answer: no refund, the model was told no decision arrived, and a yes after that raised an error. That's the behaviour I want everywhere.

## The rule: no answer means no action

1. **Give every request a deadline.** At the deadline it's a no.
2. **Tell somebody.** Someone other than the person who didn't answer, or it gets lost twice.
3. **Read the facts again right before acting.** Is the order still not refunded? Is the amount still the same?
4. **Let one yes run one action.** The first answer counts, and one worker gets to act on it.

A yes is about what the person saw. One reply in [a LangChain forum thread](https://forum.langchain.com/t/notifying-humans-from-interrupt-quiet-hours-expiry-and-per-person-limits-across-graphs/4854) puts it well: an approval after two days "was given against whatever the reviewer saw two days ago". They block the action if a fact has moved, and I copied that. People in [an n8n forum thread](https://community.n8n.io/t/330283) landed on nearly the same rules. One of them compares only the fields the action touches, because a changed timestamp kept killing good approvals. Do that with `facts` too.

[approval_deadline.py](/notes/approval_deadline.py) does all four. One file, one SQLite database, no packages.

```python the whole flow
from approval_deadline import Desk

desk = Desk("approvals.db", tell=send_to_slack)      # your own function, gets the request as a dict

id = desk.ask("refund_order", {"order": "A-100", "amount": 40},
              facts={"refunded": 0, "status": "delivered"}, ttl=4 * 3600)

desk.decide(id, True, by="sam")                      # your button: "approved", "expired" or who was first
desk.run(id, read_facts, refund_order)               # your worker: runs once, or not at all
desk.sweep()                                         # cron, every minute: closes old ones, calls tell()
```

```diagram How a request can end
 ask ──► waiting ──► approved ──► facts the same? ──► run ──► done
            │            │              │              │
            │            │              ▼              ▼
            │            │           changed        unclear
            ▼            ▼
         expired      expired (nobody started it within 5 minutes)

 expired, changed, unclear: no retry, somebody gets told
 a no from the person ends it at "rejected"
```

Some choices in there:

- **The sweep only tells people.** If your cron job dies, late clicks still get refused, because `decide` and `run` look at the clock themselves.
- **Exactly at the deadline is too late.** The clock is read after the database lock is taken, so a click that had to wait in line can't sneak in with an old time.
- **The action gets the stored arguments.** If the agent changes its mind about the amount, that's a new request.
- **"Unclear" stays unclear.** If the payment call times out, the refund may have happened. The desk won't try again by itself.

With an SDK, keep its approval switched on and let the desk decide what you tell it:

```python OpenAI Agents SDK, after somebody clicked or the sweep closed it
verdict = desk.claim(id, read_facts)
if verdict == "go":
    state.approve(item)
    result = await Runner.run(agent, state)          # needs failure_error_function=None on the tool, see below
    desk.finish(id, True)
elif verdict in ("expired", "changed", "rejected"):
    state.reject(item, rejection_message=f"not done: {verdict}")
    result = await Runner.run(agent, state)
```

Put `failure_error_function=None` in the tool's `@function_tool(...)`. By default this SDK catches the tool's error and hands it to the model as text. I tried it with a refund that times out: the run ended fine and the desk said `done`. With `None` the error came through, and after 5 minutes the sweep reported it as `unclear`.

I put the desk in front of all three SDKs and repeated the bad cases. Yes after 90 days: 0 refunds. Yes in time, but already refunded: 0. Two yeses at once: 1.

[The tests](/notes/approval-deadline-tests.py) use a fake clock for everything about time: a millisecond before the deadline, exactly on it, a worker that was down. For the races, four real processes click approve and reject together, then four workers grab the same yes. 17 tests. I also broke the desk in 15 ways, like comparing with `>` instead of `>=`, and the tests went red every time.

## How long should the deadline be?

Shorter than the time your facts stay true. For a refund I'd start with a few hours, for a reply to a waiting customer with minutes. That's my guess, so measure how fast people answer and adjust. If most requests expire, you probably ask about [too many small things](/notes/human-checks-every-ai-answer-time-saved-mistakes-missed).

First make sure the risky tools ask at all. [A tool nobody listed doesn't](/notes/agent-tool-approval-unlisted-tools-run).

## What I didn't check

- I didn't run any of the products in the table. Set the shortest timeout on a test workflow, don't answer, and look at what the next step does. Then click late. For n8n, [somebody measured it](https://community.n8n.io/t/328231) on 2.47.7: a late click on Send and Wait got "No action required", and limits under a minute fired almost a minute late.
- One version of each SDK, on Chat Completions style calls to a fake model. Temporal, DBOS and other durable engines can add their own limits. OpenAI's beta reasoning deadline is a separate clock, and I didn't test it.
- "90 days" means I moved the saved dates. I didn't wait. LangGraph's checkpoint IDs contain a time too, and I left those alone. In LangGraph I used the in-memory store and saved it to a file myself.
- There's still a tiny gap between reading the facts and acting. If your API accepts "only if the refunded amount is still 0" or an idempotency key, send that too.
- The desk needs one machine, a correct clock, and your own check of who clicked. It stores the arguments and facts, so treat the file as customer data.

Run [approval-pause-test.py](/notes/approval-pause-test.py) on your own versions, with `approval_deadline.py` in the same folder. It takes about 20 seconds and needs no API key.

## Quick answers

### Does an n8n approval expire by itself?

Not in the source of 3.8.2. Without Limit Wait Time, Send and Wait is set to wait until 1 January 3000. The docs describe the option, and I found no default there. When you add the option, it starts at 45 minutes.

### Can someone still approve a Power Automate request after 30 days?

The request stays in the action center, but Microsoft says the flow has failed by then. So don't count on the click doing anything, unless you built a second flow that reacts to responses.

### Should an approval ever continue on timeout?

Only when doing nothing is worse than doing it wrong, and you'd be fine with no approval step at all. Then call it a delay with a stop button, so nobody thinks a person said yes.

## Sources

- [Cloudflare Agents: human in the loop](https://developers.cloudflare.com/agents/concepts/agentic-patterns/human-in-the-loop/index.md)
- [Elastic: waitForApproval step](https://www.elastic.co/docs/explore-analyze/workflows/steps/wait-for-approval)
- [Elastic: human in the loop](https://www.elastic.co/docs/explore-analyze/workflows/authoring-techniques/human-in-the-loop)
- [HITL Platform: answer types and deadline](https://docs.hitl.sh/responses/types)
- [HITL Platform: executions](https://docs.hitl.sh/concepts/executions)
- [HiveMQ: set human oversight](https://docs.hivemq.com/hivemq-platform/act/set-human-oversight.html)
- [HiveMQ: respond to a feedback request](https://docs.hivemq.com/hivemq-platform/act/respond-to-feedback.html)
- [HubSpot: custom workflow actions reference](https://developers.hubspot.com/docs/api-reference/latest/automation/workflow-actions/custom-action-reference)
- [HubSpot: set up quote approvals (16 December 2026)](https://knowledge.hubspot.com/quotes/set-up-quote-approvals)
- [LangChain docs: LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangChain docs: TTLs on LangSmith](https://docs.langchain.com/langsmith/configure-ttl)
- [LangChain forum: notifying humans from interrupt() (November 2026)](https://forum.langchain.com/t/notifying-humans-from-interrupt-quiet-hours-expiry-and-per-person-limits-across-graphs/4854)
- [Make: Human in the Loop app](https://apps.make.com/human-in-the-loop-enterprise)
- [Microsoft: human supervision for computer use (21 October 2026)](https://learn.microsoft.com/en-us/microsoft-copilot-studio/human-supervision-computer-use)
- [Microsoft: known issues with approvals (30 April 2026)](https://learn.microsoft.com/en-us/power-automate/approvals-known-issues)
- [Microsoft: Power Automate limits (10 November 2026)](https://learn.microsoft.com/en-us/power-automate/limits-and-config)
- [Microsoft: create and test an approval workflow](https://learn.microsoft.com/en-us/power-automate/modern-approvals)
- [n8n: Chat node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-langchain.chat)
- [n8n forum: late clicks measured on 2.47.7 (November 2026)](https://community.n8n.io/t/328231)
- [n8n forum: what an approval step should do when nobody answers (November 2026)](https://community.n8n.io/t/330283)
- [n8n 3.8.2 source: wait limit](https://github.com/n8n-io/n8n/blob/n8n%403.8.2/packages/nodes-base/utils/sendAndWait/configureWaitTillDate.util.ts)
- [n8n 3.8.2 source: approval answers for agent tools](https://github.com/n8n-io/n8n/blob/n8n%403.8.2/packages/%40n8n/nodes-langchain/utils/agent-execution/processHitlResponses.ts)
- [OpenAI Agents SDK 0.30.0 docs: human in the loop](https://github.com/openai/openai-agents-python/blob/v0.30.0/docs/human_in_the_loop.md)
- [Pydantic AI docs: HandleDeferredToolCalls](https://pydantic.dev/docs/ai/capabilities/handle-deferred-tool-calls/)
- [Pydantic AI docs: deferred tools](https://pydantic.dev/docs/ai/tools-toolsets/deferred-tools/)
- [Slack: build a workflow](https://slack.com/help/articles/17542172840595-Build-a-workflow--Create-a-workflow-in-Slack)
- [Workato: Assign task to user](https://docs.workato.com/en/agentic/agent-studio/workato-genie-connector/actions/assign-task-to-user)
- [Workato: business approvals](https://docs.workato.com/en/agentic/agent-studio/business-approvals.html)
- [Zapier: Human in the Loop, Request Approval (1 December 2026)](https://help.zapier.com/hc/en-us/articles/38731463206029)
- [Zapier: Human in the Loop statuses (1 December 2026)](https://help.zapier.com/hc/en-us/articles/38838306755981)
- [Zapier: Slack Request Approval action (29 May 2026)](https://help.zapier.com/hc/en-us/articles/35891060646413)
- [Zapier: approval steps for Agents (1 October 2026)](https://help.zapier.com/hc/en-us/articles/41776074420493)
- [Zapier: zapier-durable README](https://github.com/zapier/zapier-durable)
