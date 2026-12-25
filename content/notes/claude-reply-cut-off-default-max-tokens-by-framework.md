---
name: The limit you never set
kind: Debugging
short: Claude needs a max_tokens on every request, so your framework picks one for you. I captured the number each library sends and what your code sees when Claude hits it.
metaTitle: Claude Reply Cut Off? Default max_tokens by Framework
metaDesc: LangChain sends 4096 for a Claude name it doesn't know, LiteLLM 128000, Instructor always 4096. Captured requests, and a check for cut-off replies.
h1: Why Claude stops mid-sentence when you never set max_tokens
published: 2026-12-26
updated: 2026-12-26
order: 70
group: Engineering
services: llm-application-development
related: llm-stream-cut-off-no-error, json-repair-truncated-output-wrong-values, llm-sdk-default-timeouts-retries, langchain-with-structured-output-returns-none-no-error
---

Your framework set a limit for you. Claude's API requires `max_tokens`, so libraries fill it in when you don't. For current Claude models LangChain, LiteLLM and Pydantic AI send the model's maximum, 128,000 on the newest. For a model name they don't know, LangChain sends 4,096, Pydantic AI 16,384 and LiteLLM 128,000. Instructor sends 4,096 for everything. When Claude hits the limit you usually get half an answer and no error. Set the number yourself and check the stop reason.

## The number each library sends

I pointed each library at a fake Claude on my laptop, set no limit, and read the request body. Streaming or not made no difference to the number.

^ max_tokens in the captured request when the caller sets none. The last column is a name the library has never seen, like an alias on your proxy
| Library | Opus 5.6, Sonnet 5.6, Fable 5.2, Haiku 5.5 | Haiku 4.5, Opus 4.5 | `prod-claude` |
|---|---|---|---|
| Model's real limit | 128K | 64K | depends on what's behind it |
| Instructor 1.18.0, `from_provider` | **4,096** | **4,096** | **4,096** |
| langchain-anthropic 1.9.3 | 128,000 | 64,000 | **4,096** |
| LiteLLM 1.115.0 | 128,000 | 64,000 | 128,000 |
| OpenAI Agents SDK 0.30.0, through LiteLLM | 128,000 | 64,000 | 128,000 |
| Pydantic AI 2.84.0 | 128,000 | 64,000 | **16,384** |

The real limits are from Anthropic's [models page](https://platform.claude.com/docs/en/models/overview), opened today. The plain Anthropic Python SDK isn't in the table because it has no default: leave `max_tokens` out and you get a `TypeError`.

4,096 tokens is about 2,300 words, going by the words-per-token ratio on that same page. And your answer doesn't get all of it.

## Thinking eats the same limit

Anthropic's docs say `max_tokens` ["covers thinking and text together"](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/configuration), and thinking counts [even when its content isn't returned](https://platform.claude.com/docs/en/build-with-claude/effort). On Opus 5.6, Sonnet 5.6 and Fable 5.2 thinking is always on.

So with 4,096 you can get a half sentence, or no text at all. A [bug report from November](https://github.com/TencentCloud/octop-harness/issues/212) shows the second one, with MiMo and GLM models behind a relay that speaks Claude's API. LangChain didn't know the names, and 108 replies failed in 15 days. Each had only a thinking block, `stop_reason: "max_tokens"` and exactly 4,096 output tokens. To the user it looked like the agent didn't reply.

## Where the number comes from

```diagram What happens to a missing max_tokens
 you: model="prod-claude", no max_tokens
        │
        ▼
 is the name in the library's own model list?
        ├── yes ──► that model's maximum
        └── no  ──► a constant: 4096, 16384 or 128000
        │
        ▼
 Claude stops there, HTTP 200
```

I followed it in the installed source:

- **Instructor:** `v2/auto_client.py`, line 574. `from_provider` sets 4096 without looking at the model. `from_anthropic` sets nothing, and then the SDK raises.
- **LangChain:** `chat_models.py`, line 1931, looks the exact name up in `data/_profiles.py`. The fallback is on line 159.
- **LiteLLM:** `llms/anthropic/chat/transformation.py`, line 976, reads its model table. The fallback is in `constants.py`, line 739, and the environment variable `DEFAULT_ANTHROPIC_CHAT_MAX_TOKENS` changes it.
- **Pydantic AI:** `profiles/anthropic.py`, line 611, matches the start of the name. The fallback is in `models/anthropic/_request_params.py`, line 111.

That "exact name" is the part that bites. LangChain also sent 4,096 for `anthropic/claude-opus-5-6` and `us.anthropic.claude-opus-5-6`, which are the same model with a prefix.

## An upgrade can move it, both ways

- **New model, slightly old LangChain.** Opus 5.6 came out on [December 21](https://platform.claude.com/docs/en/release-notes/overview). The [model list in langchain-anthropic 1.9.2](https://github.com/langchain-ai/langchain/blob/langchain-anthropic%3D%3D1.9.2/libs/partners/anthropic/langchain_anthropic/data/_profiles.py) doesn't have it, and [1.9.3](https://github.com/langchain-ai/langchain/blob/langchain-anthropic%3D%3D1.9.3/libs/partners/anthropic/langchain_anthropic/data/_profiles.py) does. By the source, 1.9.2 sends 4,096 for the newest Claude.
- **Old model, new LangChain.** `claude-sonnet-4-5` was in the list with 64,000 up to 1.7.13 and is gone in 1.8.0. On 1.9.3 I captured 4,096. The Claude API [retired that model](https://platform.claude.com/docs/en/about-claude/model-deprecations) in November, so this only matters if a gateway still serves it to you under that name.
- **LiteLLM's fallback jumped.** A [change merged in October](https://github.com/BerriAI/litellm/pull/48502) raised it from 4,096 to 128,000. It's in 1.109.0. The 1.108 line still gets releases, and 1.108.35 from this week still says 4,096. LiteLLM's [Anthropic page](https://docs.litellm.ai/docs/providers/anthropic) says 4,096 too, which isn't what 1.115.0 sent me.

A high fallback has its own problem. If `prod-claude` is really Haiku 4.5, then 128,000 is above its limit, and that same pull request says Anthropic answers with a 400. At least you notice a 400.

I ran the LangChain 1.9.3 and LiteLLM 1.115.0 numbers. The other versions I only read.

## What your code sees when Claude hits the limit

I made the fake server stop with `stop_reason: "max_tokens"` in three places: mid-sentence, before any text, and inside a tool call where the model was still writing `1250` and had got to `12`. All made up, including the refund.

^ What the caller gets when the reply stops at max_tokens. Same result with and without streaming unless it says so
| Library | Half a sentence | Only thinking | Half a tool call |
|---|---|---|---|
| Instructor | `create` raises, `create_partial` gives an empty stream | same | `create` raises, `create_partial` returns **amount=12** |
| LangChain agent | half answer, no error | empty string, no error | **runs the refund with 12** |
| LiteLLM | half answer, `finish_reason` is `length` | empty, `length` | returns the half call, `length` |
| OpenAI Agents SDK, through LiteLLM | half answer, no error | empty string, no error | not streamed: **runs it with 12**. Streamed: the tool fails and the run goes on |
| Pydantic AI, known model, no limit set | half answer, no error | raises `OutputTokenLimitExceeded` | raises `IncompleteToolCall` |

Nobody printed a warning about the limit. I had Python warnings and logging switched on. The closest was LiteLLM logging that it had repaired some truncated arguments, when the Agents SDK sent the half call back.

**About the tool call without streaming:** I don't know exactly what Claude puts in `input` there. Anthropic's docs say the reply can contain [an incomplete tool use block](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons), and that with strict tools the cut-off call can be missing. My server sent `{"order_id": "A1", "amount": 12}`. The streamed case is safer ground, because there the raw text just stops.

It matters for Pydantic AI. With its own 128,000 it streams behind your back and sees the broken JSON. For `prod-claude` it sent 16,384 without streaming, got my already parsed `12`, and ran the refund. With `max_tokens=64000` on the same alias it streamed, and raised. So the number decides, not the name: with `max_tokens=16000` on Opus 5.6 it didn't stream, and ran the refund too. And if Claude wrote some text before the call, `run_stream` just returned that text, with no error.

Why a half number turns into a normal number is its own story: [repairing cut-off JSON](/notes/json-repair-truncated-output-wrong-values).

## The fix: say the number

^ Where to set it
| Library | Setting |
|---|---|
| Instructor | `from_provider("anthropic/...", max_tokens=16000)` |
| LangChain | `ChatAnthropic(model="prod-claude", max_tokens=64000)` |
| LiteLLM | `completion(..., max_tokens=64000)` |
| OpenAI Agents SDK | `ModelSettings(max_tokens=64000, include_usage=True)` |
| Pydantic AI | `Agent(model, model_settings={"max_tokens": 64000})` |

64,000 fits every model in the first table. It's also where Anthropic says to [start on Opus 5.6](https://platform.claude.com/docs/en/build-with-claude/effort) at `xhigh` or `max` effort, with 128,000 for agentic coding. If the reply should be short, go lower, but leave room for thinking.

Three traps I hit:

- **LangChain's `profile=` doesn't help.** `ChatAnthropic(model="prod-claude", profile={"max_output_tokens": 128000})` still sent 4,096.
- **LangChain keeps the first model's number.** I built it with Haiku 4.5, switched with `.bind(model="claude-opus-5-6")`, and it sent 64,000.
- **Big numbers want streaming.** The Python SDK refuses a non-streaming request [above 21,333](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/configuration) with a `ValueError`. That's why Instructor gets 16,000 above. LangChain and LiteLLM got past that check and sent 128,000 without streaming, so stream long answers yourself.

If your proxy resolves the alias, set it there too. LiteLLM's `Router` with `prod-claude` pointing at Haiku 4.5 sent the right 64,000. But when LangChain sits in front of a proxy, the request already says 4,096 when it arrives.

## Check your own versions

[claude-default-max-tokens.py](/notes/claude-default-max-tokens.py) does the capture for whatever you have installed. It uses a dummy key and a server on your own machine.

```text python claude-default-max-tokens.py claude-opus-5-6 claude-haiku-4-5 prod-claude
max_tokens sent                claude-opus-5-6  claude-haiku-4-5  prod-claude
instructor 1.18.0                         4096              4096         4096
langchain-anthropic 1.9.3               128000             64000         4096
litellm 1.115.0                         128000             64000       128000
openai-agents 0.30.0                    128000             64000       128000
pydantic-ai-slim 2.84.0                 128000             64000        16384
```

Add `--cut` to see what comes back when the limit hits.

## Catch the cut-off reply

[claude_cut_off.py](/notes/claude_cut_off.py) is one small function that reads the signal in most of them. It goes by different names:

^ Where the stop reason ends up
| Library | Cut off if |
|---|---|
| Anthropic SDK | `msg.stop_reason == "max_tokens"` |
| Instructor | `create` raises `IncompleteOutputException`. `create_partial` tells you nothing |
| LangChain | `msg.response_metadata["stop_reason"] == "max_tokens"` |
| LiteLLM | `r.choices[0].finish_reason == "length"` |
| OpenAI Agents SDK, through LiteLLM | the reason is gone, so compare token counts |
| Pydantic AI | `result.response.finish_reason == "length"` |

After an agent run it's too late, because the tool already ran. So check between the model and the tool:

```python LangChain agent: stop before the tool runs
from langchain.agents.middleware import after_model
from claude_cut_off import CutOff, cut_off

@after_model
def stop_if_cut(state, runtime):
    if cut_off(state["messages"][-1]):
        raise CutOff("raise max_tokens or lower the effort")

agent = create_agent(llm, tools=tools, middleware=[stop_if_cut])
```

```python OpenAI Agents SDK through LiteLLM: count, because the reason is lost
from agents import RunHooks
from claude_cut_off import CutOff, cut_off_by_count

class StopIfCut(RunHooks):
    async def on_llm_end(self, context, agent, response):
        if cut_off_by_count(response.usage.output_tokens, agent.model_settings.max_tokens):
            raise CutOff("raise max_tokens or lower the effort")

result = await Runner.run(agent, "...", hooks=StopIfCut())
```

Both stopped the half refund, streamed and not, and let a finished reply through. The count is a workaround. It needs a `max_tokens` you set yourself, and for streamed runs `include_usage=True` from the table above. Without that the count is 0, and the function raises a `ValueError` because it can't tell. It also assumes Claude uses the limit to the last token. The models in that bug report did. I haven't checked it on real Claude.

When it fires, ask again with a higher limit or lower effort. Asking again with the same limit can end the same way.

## Libraries I read but didn't run

These aren't installed here, so I read their source on GitHub today.

^ Default in the source when you set nothing. Main branch, except LiveKit
| Library | Default for Claude |
|---|---|
| [Agno](https://github.com/agno-agi/agno/blob/main/libs/agno/agno/models/anthropic/claude.py) | 8,192 |
| [CrewAI](https://github.com/crewAIInc/crewAI/blob/main/lib/crewai/src/crewai/llms/providers/anthropic/completion.py) | the model's maximum, 32,000 for names it doesn't know, which includes Haiku 5.5 |
| [Google ADK](https://github.com/google/adk-python/blob/main/src/google/adk/models/anthropic_llm.py) | 8,192 |
| [Haystack](https://github.com/deepset-ai/haystack-core-integrations/blob/main/integrations/anthropic/src/haystack_integrations/components/generators/anthropic/chat/chat_generator.py) | 8,192 |
| [LangChain JS](https://github.com/langchain-ai/langchainjs/blob/main/libs/providers/langchain-anthropic/src/chat_models.ts) | 16,384 for the Claude 4 and 5 names it lists. 4,096 for names it doesn't, which includes Haiku 5.5 |
| [LiveKit Agents 1.9.7](https://github.com/livekit/agents/blob/livekit-agents@1.9.7/livekit-plugins/livekit-plugins-anthropic/livekit/plugins/anthropic/llm.py) | 1,024 |
| [LlamaIndex](https://github.com/run-llama/llama_index/blob/main/llama-index-integrations/llms/llama-index-llms-anthropic/llama_index/llms/anthropic/base.py) | 512 |
| [Pipecat](https://github.com/pipecat-ai/pipecat/blob/main/src/pipecat/services/anthropic/llm.py) | 4,096 |
| [Vercel AI SDK](https://github.com/vercel/ai/blob/main/packages/anthropic/src/anthropic-model-catalog.ts) | the model's maximum. Unknown: 128,000 if the name contains `claude-`, else 4,096. Both add a warning |

LiveKit's is low, but its code is loud about it: a cut reply logs a warning, and a cut tool call raises.

## Limits

- One version of each library, Python 3.12, one fake server. No real Claude call.
- I kept LiteLLM on the model table inside the package. By default it downloads a newer one at start, so yours may know more names.
- The only Node package I had that can call Claude is `openai` 6.49.0, against an OpenAI-style endpoint. It sends no `max_tokens` at all. Anthropic's [compatibility page](https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk) lists the field, but I found no default there.
- Instructor's default mode forces a tool call. Opus 5.6, Sonnet 5.6 and Fable 5.2 [reject that with a 400](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools), so I ran its cut-off tests as Haiku 5.5.

## Quick answers

### Does Claude have a default max_tokens?

No. The Messages API requires the field, so any default you see comes from your library or proxy.

### Why is Claude's reply empty with stop_reason max_tokens?

Thinking probably used the whole limit before the answer started. Raise `max_tokens` or lower the effort. If your model name is an alias, first check that your library isn't sending 4,096.

### Is this the same as a stream that breaks?

No. At the token limit Claude tells you why it stopped. When a stream dies there may be [no stop reason at all](/notes/llm-stream-cut-off-no-error), and you need a different check.

## Sources

- [Anthropic: models overview](https://platform.claude.com/docs/en/models/overview)
- [Anthropic: handling stop reasons](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)
- [Anthropic: thinking configuration, output limits and long requests](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/configuration)
- [Anthropic: effort](https://platform.claude.com/docs/en/build-with-claude/effort)
- [Anthropic: release notes](https://platform.claude.com/docs/en/release-notes/overview)
- [Anthropic: model deprecations](https://platform.claude.com/docs/en/about-claude/model-deprecations)
- [Anthropic: define tools, forced tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)
- [LiteLLM pull request 48502: raise the fallback to 128000](https://github.com/BerriAI/litellm/pull/48502)
- [LiteLLM: Anthropic provider page](https://docs.litellm.ai/docs/providers/anthropic)
- [LangChain: model list in langchain-anthropic 1.9.3](https://github.com/langchain-ai/langchain/blob/langchain-anthropic%3D%3D1.9.3/libs/partners/anthropic/langchain_anthropic/data/_profiles.py)
- [octop-harness issue 212: thinking models capped at 4096](https://github.com/TencentCloud/octop-harness/issues/212)
