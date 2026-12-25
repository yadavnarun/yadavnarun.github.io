---
name: The agent that never stops asking
kind: Experiment
short: I gave ten agent loops a fake model that asks for the same tool for ever. Some stopped after 5 model calls, one had no limit at all, and two voice agents handing over to each other never stopped.
metaTitle: AI Agent Infinite Loop: Default Step Limits, Tested
metaDesc: An endless loop run through 10 agent loops: how many model and tool calls each default allows, what you get back at the limit, and what it doesn't catch.
h1: What stops an AI agent from looping forever? The default limits, tested
published: 2026-12-26
updated: 2026-12-26
order: 58
group: Engineering
services: llm-application-development, ai-automation, architecture-review
related: agent-tool-raises-exception-crash-or-message, langgraph-retry-policy-default-errors-tool-runs-twice, agent-tool-approval-unlisted-tools-run
---

A step limit stops it, and the defaults are far apart. With a fake model that never stops asking for a tool, LiveKit ended after 5 model calls, LiteLLM's chat loop after 6, OpenAI Agents and Google after 10, OpenAI's Python runner after 20, Pydantic AI after 50, LangChain after 5,000. Anthropic's tool runner has no limit. By then the tools have already run, and in some of these you get no error at all.

## The endless loop, everywhere

The fake model runs on my laptop and answers every request with the same call, `check_order(17)`. The order is made up and always "still processing". Default settings, plus my own stop at 150 calls so nothing runs away.

^ One tool call per answer, default limits. Python unless it says Node. 25 December 2026.
| Loop | Default | Model calls | Tool runs | What you get at the limit | Results so far |
|---|---|---|---|---|---|
| Anthropic SDK tool runner | [none](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/lib/tools/_beta_runner.py#L957) | still going at 150 | still going at 150 | nothing, it goes on | only if you collect them |
| Google Gen AI SDK | [10 model calls](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/_extra_utils.py#L57) | 10 | 9 | **no error, `.text` is `None`** | in the chat history |
| LangChain `create_agent` | [9,999 graph steps](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/factory.py#L1935) | 5,000 | 4,999 | `GraphRecursionError` | only with a checkpointer |
| LangGraph, model node and tool node | [10,007 graph steps](https://github.com/langchain-ai/langgraph/blob/1.3.6/libs/langgraph/langgraph/_internal/_config.py#L43) | 5,004 | 5,003 | `GraphRecursionError` | only with a checkpointer |
| LiteLLM `Chat` | [5 tool rounds](https://github.com/BerriAI/litellm/blob/v1.115.0/litellm/chat/core.py#L129) | 6 | 5 | an error event: "The chat turn failed." | **dropped from the saved chat** |
| LiveKit Agents, Python and Node | [3 tool steps](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/voice/agent_session.py#L437) | 5 | 4 | a spoken answer, warning in the log | in the session history |
| OpenAI Agents SDK | [10 turns](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/run_config.py#L48) | 10 | 10 | `MaxTurnsExceeded` | on the exception, `.run_data` |
| OpenAI Node SDK, `runTools` | [10 model calls](https://github.com/openai/openai-node/blob/v6.49.0/src/lib/AbstractChatCompletionRunner.ts#L38) | 10 | 10 | **no error, the answer is `null`** | in `runner.messages` |
| OpenAI Python SDK, `ResponsesToolRunner` | [20 model calls](https://github.com/openai/openai-python/blob/v3.76.1/src/openai/lib/responses_tool_runner.py#L1241) | 20 | 19 | `ToolRunnerError` | only the ids of the calls |
| Pydantic AI | [50 model calls](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/pydantic_ai_slim/pydantic_ai/usage.py#L578) | 50 | 50 | `UsageLimitExceeded`, a warning before call 40 | with `capture_run_messages()` |

Versions: anthropic 2.25.0, google-genai 3.12.0, langchain 1.7.1, langgraph 1.3.6, litellm 1.115.0, livekit-agents 1.9.7, @livekit/agents 1.12.1, openai-agents 0.30.0, openai 3.76.1 (Python) and 6.49.0 (Node), pydantic-ai-slim 2.84.0. The two big LangChain numbers come from separate runs, all the way to the end.

[agent-loop-limit-test.py](/notes/agent-loop-limit-test.py) and [agent-loop-limit-test.mjs](/notes/agent-loop-limit-test.mjs) print this for the versions you have. No API key, a few seconds.

Two I didn't have here, so I only read about them: the Claude Agent SDK has [no turn limit by default](https://code.claude.com/docs/en/agent-sdk/agent-loop). CrewAI asks for a best answer at the limit, which is [20 in the docs](https://docs.crewai.com/en/concepts/agents) and [25 in the code of 1.15.54](https://github.com/crewAIInc/crewAI/blob/1.15.54/lib/crewai/src/crewai/agents/agent_builder/base_agent.py#L291).

## A 10 isn't always a 10

**They count different things.** LangChain and LangGraph count graph steps, and one round is two steps: the model, then the tools. So `recursion_limit=10` gave me 5 model calls. LiveKit counts tool rounds, lets one more through than the number says, then asks for an answer with tools off. That's how 3 becomes 4 tool runs and 5 model calls.

**Parallel calls are free.** I let the model ask for three tools at once. Every loop still counted that as one, so the limits stayed the same and the tool runs tripled: 30 in OpenAI Agents, 150 in Pydantic AI, 12 in LiveKit.

**The last tool often runs for nobody.** In OpenAI Agents, Pydantic AI and OpenAI's Node runner, the tool from the last allowed answer still runs, and the model never sees the result. Same for Anthropic's `max_iterations`, and for LangChain when your step limit is an even number. If that tool sends a refund, the refund is out and nobody told the user. Google [skips it on purpose](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/models.py#L6230), and so do LiteLLM and OpenAI's Python runner. Before you run the whole thing again after a limit, read [what happens when a tool runs twice](/notes/langgraph-retry-policy-default-errors-tool-runs-twice).

## A sub-agent multiplies the limit

Now the tool is itself an agent, stuck in the same loop.

^ An agent inside a tool, both looping, default limits
| Loop | Model calls | Inner tool runs | Why |
|---|---|---|---|
| Google Gen AI SDK | 100 | 81 | 9 inner runs of 10, plus 10 outside |
| OpenAI Agents SDK, `as_tool()` | 110 | 100 | 10 inner runs of 10, plus 10 outside |
| OpenAI Node SDK, `runTools` | 110 | 100 | the same |
| OpenAI Python SDK, `ResponsesToolRunner` | 21 | 19 | the inner error ends the outer run |
| Pydantic AI | 51 | 50 | the inner error ends the outer run |
| Pydantic AI with `usage=ctx.usage` | 50 | 49 | both share one budget |

With Anthropic and LangChain the inner agent was still going when I stopped it at 150. I didn't build this case for LiteLLM or LiveKit.

In OpenAI Agents the inner `MaxTurnsExceeded` becomes a normal tool error, so the outer agent just asks again. (Which frameworks do that is in [the note on tool errors](/notes/agent-tool-raises-exception-crash-or-message).) With `as_tool(..., max_turns=3)` and `max_turns=6` outside, 110 went down to 24.

A limit on the outer agent doesn't always reach the inner one. I put `recursion_limit=10` on a LangGraph graph with a `create_agent` inside a tool, and the inner agent was still going at 200 model calls, because it brings its own 9,999.

## Loops the limit doesn't catch

### Two agents handing over to each other

Sales hands over to billing, billing hands back to sales. OpenAI Agents counts that across agents and stopped after 10. LangGraph counts every handover as a graph step, so 10,007 is the end there too. (With a limit of 10 it stopped at 10. I didn't run the default to the end.)

LiveKit never stopped, in Python or Node. I ended it myself, at 1,000 model calls in Python and 150 in Node. The counter belongs to [one reply](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/voice/speech_handle.py#L62), and a new agent that calls `generate_reply()` in `on_enter` starts a new reply at 1. That's the pattern in [LiveKit's handoff docs](https://docs.livekit.io/agents/logic/agents-handoffs/), and I ran it their way too, with the same result. My agents are as stubborn as it gets. Real ones will probably stop and wait for the caller at some point, but I found no limit that makes them.

### The same question in other words

`search("refund policy")`, `search("refund policy 2026")`, `search("refund rules")`, no results every time. A step limit does count these. What misses them is the usual repeat detector, because it compares arguments and they're never equal. Compare the results instead.

### A tool limit that doesn't end the run

LangChain has a `ToolCallLimitMiddleware`. Its default is [`continue`](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/tool_call_limit.py#L208): block the tool and let the model decide when to end. With `run_limit=5` the tool ran 5 times and the model was still being called at 150. Use `ModelCallLimitMiddleware` for the loop itself. Its default ends the run politely, with this as the answer to your user: `Model call limits exceeded: run limit (6/6)`. So set `exit_behavior="error"` and write that sentence yourself.

## The fix: three parts

### 1. Pick the limit yourself

Count the model calls in your longest good conversation and add a few. All of these end at 6 model calls, I ran each one:

^ How to say at most 6 model calls
| Loop | Setting | What to check for |
|---|---|---|
| Anthropic SDK tool runner | `max_iterations=6` | `stop_reason == "tool_use"` |
| Google Gen AI SDK | `maximum_remote_calls: 6` | `.text` is `None` |
| LangChain `create_agent` | `ModelCallLimitMiddleware(run_limit=6, exit_behavior="error")` | `ModelCallLimitExceededError` |
| LangGraph, model node and tool node | `recursion_limit=12` | `GraphRecursionError` |
| LiteLLM `Chat` | `max_tool_rounds=5` | an event of type `error` |
| LiveKit Agents | `max_tool_steps=4`, Node `maxToolSteps: 4` | nothing, it answers |
| OpenAI Agents SDK | `max_turns=6` | `MaxTurnsExceeded` |
| OpenAI Node SDK, `runTools` | `maxChatCompletions: 6` | the answer is `null` |
| OpenAI Python SDK, `ResponsesToolRunner` | `.run(..., max_steps=6)` | `ToolRunnerError` |
| Pydantic AI | `UsageLimits(request_limit=6)` | `UsageLimitExceeded` |

Set it on every agent, the inner ones too. For LangGraph it has to be 12: with 11 I got the error even when the sixth call was a normal answer.

### 2. Stop repeats before the limit

[agent_loop_guard.py](/notes/agent_loop_guard.py) is one file, standard library only. It sits on your tools and refuses a call when:

- the same tool with the same arguments already gave the same result twice,
- a search tool gave the same result four times in a row, whatever the arguments (you switch this on per tool, because five emails that all return "ok" are fine),
- the budget for this message is used up, 12 tool calls by default, sub-agents included.

Instead of a result, the model reads `NOT RUN: check_order was already called 2 times with these arguments and nothing changed. Don't repeat this call. Tell the user what you found and what is still open.` After the second refusal no guarded tool runs any more.

### 3. Give the user a way out

"Max turns (10) exceeded" is not an answer, and neither is silence. With OpenAI Agents:

```python the whole thing
from agents import Agent, MaxTurnsExceeded, Runner, function_tool
from agent_loop_guard import guarded, run_guarded

@function_tool
@guarded
def check_order(order_id: int) -> str:
    """Look up one order."""
    return find_order(order_id)

agent = Agent(name="shop", model=model, tools=[check_order])

async def ask(message):
    return (await Runner.run(agent, message, max_turns=8)).final_output

def way_out(guard):
    return f"I checked {len(guard.log)} times and couldn't finish this. Do you want me to pass it to a person?"

async def answer(message):
    text, guard = await run_guarded(lambda: ask(message), way_out=way_out,
                                    limit_errors=(MaxTurnsExceeded,), max_calls=12)
    if guard.stopped:
        print("agent stopped:", guard.stopped, guard.log)
    return text
```

Against the endless model this gave 8 model calls, 2 tool runs, and:

```text what the user gets
I checked 2 times and couldn't finish this. Do you want me to pass it to a person?
```

`guard.log` has every finished call, so the work isn't lost when the framework drops it. Give it to the person who takes over. And only offer a person if there is one.

For a voice agent, make one guard per call, put `@guarded(guard=guard)` on the tools, handovers included, and call `guard.reset()` for every new user message. That ended the LiveKit handover loop after 4 handovers.

[The tests](/notes/agent-loop-guard-tests.py) run the guard in all the Python loops above. With one agent, the tool ran 2 times in each of them. A model that listens to the refusal was done after 4 model calls. A model that ignores it ran on to the step limit, which is why you need both.

## What this doesn't cover

- **Real models.** Mine never listens, or always does. How often a real model gets stuck, or obeys the refusal, I didn't measure. With a real one the context window will probably be full long before 5,000 calls, and then you get that error instead.
- **Model calls inside a stubborn sub-agent.** The guard stops tools. With both agents looping, OpenAI Agents still made 110 model calls, but only 2 tool runs. Part 1 fixes that.
- **Slow polling.** A job that says "pending" three times looks like a repeat. Do the waiting inside the tool, or raise `same_call`. If the result has a timestamp in it, tell the guard what to compare with `compare=`.
- **Node.** The guard is Python only. In Node you have the two settings from the table.
- **Other versions.** These numbers move. Older posts say LangGraph stops at 25. In Python that was the default [up to 1.0.5](https://github.com/langchain-ai/langgraph/blob/1.0.5/libs/langgraph/langgraph/_internal/_config.py#L31). LangGraph.js [still has 25](https://github.com/langchain-ai/langgraphjs/blob/%40langchain/langgraph%401.7.7/libs/langgraph-core/src/pregel/utils/config.ts#L45) in 1.7.7. I read that, I didn't run it.

## Quick answers

### Does the step limit count tool calls?

Usually not. Eight of these ten loops count model calls or graph steps, and LiteLLM and LiveKit count rounds. Three tool calls in one answer cost the same as one. Pydantic AI has a separate `tool_calls_limit`, off by default.

### Is the work lost when an agent hits its limit?

The side effects stay, the results often don't. OpenAI Agents puts them on the exception. LangGraph needs a checkpointer, Pydantic AI needs `capture_run_messages()`, and LiteLLM's `Chat` saves the turn without them. Keep your own log.

### What's a good max number of steps for an AI agent?

There's no number that fits everyone. Take the longest run that went well, count its model calls and add a few. Then log every run that hits the limit, because each one is either a bug or a limit that's too low.

## Sources

- [OpenAI Agents SDK docs: running agents, max_turns](https://openai.github.io/openai-agents-python/running_agents/)
- [Pydantic AI docs: usage limits](https://pydantic.dev/docs/ai/core-concepts/agent/)
- [LiveKit docs: agents and handoffs](https://docs.livekit.io/agents/logic/agents-handoffs/)
- [LangChain 1.7.1 source: ToolCallLimitMiddleware](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/tool_call_limit.py)
- [LangChain 1.7.1 source: ModelCallLimitMiddleware](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/model_call_limit.py)
- [LiveKit Agents for Node 1.12.1 source: maxToolSteps](https://github.com/livekit/agents-js/blob/%40livekit/agents%401.12.1/agents/src/voice/agent_session.ts#L266)
- [Claude Agent SDK docs: how the agent loop works](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- [CrewAI docs: agents](https://docs.crewai.com/en/concepts/agents)
- [CrewAI 1.15.54 source: max_iter](https://github.com/crewAIInc/crewAI/blob/1.15.54/lib/crewai/src/crewai/agents/agent_builder/base_agent.py#L291)
- [LangGraph 1.0.5 source: the old default of 25](https://github.com/langchain-ai/langgraph/blob/1.0.5/libs/langgraph/langgraph/_internal/_config.py#L31)
- [LangGraph.js 1.7.7 source: default of 25](https://github.com/langchain-ai/langgraphjs/blob/%40langchain/langgraph%401.7.7/libs/langgraph-core/src/pregel/utils/config.ts#L45)
