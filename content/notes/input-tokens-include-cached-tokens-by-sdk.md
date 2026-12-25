---
name: Does input_tokens include the cache?
kind: Experiment
short: I sent the same made-up Claude answer through the raw SDK and the big frameworks. The SDK says 1,000 input tokens, most of the others say 9,500, and both are right.
metaTitle: Does input_tokens Include Cached Tokens? By SDK
metaDesc: Raw Anthropic SDK: no. LangChain, LiteLLM, OpenAI Agents, Pydantic AI: yes, for Claude too. Tested fields, streaming, tool runs, and a function to fix it.
h1: Does input_tokens include cached tokens? Depends on who hands it to you
published: 2026-12-26
updated: 2026-12-26
order: 50
group: Engineering
services: llm-application-development, ai-automation
related: llm-stream-cut-off-no-error, json-dumps-unicode-tool-result-tokens, trim-chat-history-tool-use-without-tool-result
---

In the raw Anthropic SDK, no: `input_tokens` is only the new part, and you add cache reads and writes yourself. In the OpenAI and Google SDKs, yes. LangChain, LiteLLM's `completion()`, OpenAI Agents and Pydantic AI say yes for Claude too, because they've already added the cache. So the formula from Anthropic's docs is right on the SDK and counts the cache twice on a framework.

## One Claude answer, six ways to read it

I made up one usage block: 1,000 new tokens, 8,000 read from cache, 500 written to cache. That's 9,500 tokens of prompt. A fake server on my laptop returned it, and each library got the same answer.

^ The same made-up Claude answer in each Python library, 25 December 2026
| Library | Input field | It says | Cache reads | Cache writes |
|---|---|---|---|---|
| Anthropic SDK | `input_tokens` | **1,000** | `cache_read_input_tokens` | `cache_creation_input_tokens` |
| LangChain | `input_tokens` | 9,500 | `input_token_details` → `cache_read` | moves around, see below |
| LiteLLM, `completion()` | `prompt_tokens` | 9,500 | `prompt_tokens_details.cached_tokens` | `prompt_tokens_details.cache_creation_tokens` |
| LiteLLM, `anthropic.messages` | `input_tokens` | **1,000** | `cache_read_input_tokens` | `cache_creation_input_tokens` |
| OpenAI Agents through LiteLLM | `input_tokens` | 9,500 | `input_tokens_details.cached_tokens` | `input_tokens_details.cache_write_tokens` |
| Pydantic AI | `input_tokens` | 9,500 | `cache_read_tokens` | `cache_write_tokens` |

Streaming gave the same totals, once I'd asked for usage.

Three of these fields are called `input_tokens` and mean "all of it". Two have the same name and mean "the part that wasn't cached". Nothing in the object tells you which one you're holding, except the names of the fields around it.

Versions: anthropic 2.25.0, google-genai 3.12.0, instructor 1.18.0, langchain 1.7.1 with langchain-anthropic 1.9.3 and langchain-openai 1.8.11, litellm 1.115.0, livekit-agents 1.9.7, openai 3.76.1, openai-agents 0.30.0, pydantic-ai-slim 2.84.0.

[cached-token-usage-table.py](/notes/cached-token-usage-table.py) prints all of this for the versions you have. One file, no API key, and it skips what you haven't installed.

## What goes wrong

There are two formulas around, and each one breaks on the other side:

```text the right formula in the wrong place
Anthropic's:  input + reads + writes     on LangChain's numbers    9,500 + 8,000 + 500 = 18,000   (it was 9,500)
OpenAI's:     input - reads - writes     on Anthropic's numbers    1,000 - 8,000 - 500 = -7,500   (it was 1,000)
```

The first one looks plausible, so nobody notices. The second one at least looks broken. PostHog's Python SDK had a cousin of it: LangChain had already changed the Claude numbers, a fix for that was also applied to OpenAI, and the result was [incorrect costs, "even negative ones"](https://github.com/PostHog/posthog-python/pull/369).

LiteLLM is the easiest one to get wrong. Its usage object also has `cache_read_input_tokens` and `cache_creation_input_tokens` at the top level, with Anthropic's names. Code that sees those and thinks "ah, Anthropic" adds them to a `prompt_tokens` that already has them. Look for `prompt_tokens` first.

## OpenAI and Gemini are easier

Here the raw SDK already says 9,500, and every framework I ran leaves it alone.

^ Where the numbers are when the model is from OpenAI or Google
| Library | Input, cache included | Cache reads | Cache writes |
|---|---|---|---|
| Google Gen AI SDK | `prompt_token_count` | `cached_content_token_count` | no field |
| LangChain with OpenAI | `input_tokens` | `input_token_details` → `cache_read` | `input_token_details` → `cache_creation` |
| LiteLLM, `completion()` | `prompt_tokens` | `prompt_tokens_details.cached_tokens` | `prompt_tokens_details.cache_creation_tokens`, not for Gemini |
| LiveKit, one LLM call | `prompt_tokens` | `prompt_cached_tokens` | `cache_creation_tokens` |
| LiveKit, `session.usage` | `input_tokens` | `input_cached_tokens` | `input_cache_creation_tokens` |
| OpenAI SDK, Chat | `prompt_tokens` | `prompt_tokens_details.cached_tokens` | `prompt_tokens_details.cache_write_tokens` |
| OpenAI SDK, Responses, and OpenAI Agents | `input_tokens` | `input_tokens_details.cached_tokens` | `input_tokens_details.cache_write_tokens` |
| Pydantic AI | `input_tokens` | `cache_read_tokens` | `cache_write_tokens`, 0 for Gemini |

Two things to watch:

- **OpenAI has a write count now.** [Its docs](https://developers.openai.com/api/docs/guides/prompt-caching) get the ordinary input with `12000 - 4000 - 7000`, so both reads and writes come off. Older code only subtracts the reads.
- **LiveKit has a `cache_read_tokens` field that stayed at 0** in my OpenAI runs, with 8,000 tokens read. The number is in `prompt_cached_tokens`.

The provider half is well documented, so I'll keep it short. [Anthropic](https://platform.claude.com/docs/en/build-with-claude/prompt-caching#tracking-cache-performance): total is reads plus writes plus `input_tokens`. [Google](https://ai.google.dev/api/generate-content): `promptTokenCount` "includes the number of tokens in the cached content". For many more vendors, NVIDIA has [a list of raw usage fields](https://docs.nvidia.com/aiperf/reference/vendor-usage-field-reference).

## LangChain moves the cache writes

The total was right every time. The write count wasn't where I looked:

```text the same Claude answer through ChatAnthropic
invoke   input_token_details = {cache_read: 8000, cache_creation: 0, ephemeral_5m_input_tokens: 500, ephemeral_1h_input_tokens: 0}
stream   input_token_details = {cache_read: 8000, cache_creation: 500}
```

If the answer says how long the cache entries live, LangChain puts the writes under those keys and [sets `cache_creation` to 0](https://github.com/langchain-ai/langchain/blob/langchain-anthropic%3D%3D1.9.3/libs/partners/anthropic/langchain_anthropic/chat_models.py#L3773), on purpose, so nobody adds them twice. When streaming, it reads the last usage event, and in [Anthropic's type for that event](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/types/message_delta_usage.py) there's no such split. A dashboard that only reads `cache_creation` shows writes for streamed calls and zero for the rest. If you sum both kinds, add all three keys.

With OpenAI's priority or flex tier the keys get a prefix, like `priority_cache_read`. LangSmith's docs [warn about that one](https://docs.langchain.com/langsmith/cost-tracking), and with priority I got the same.

## Several requests: summed, or only the last one?

An agent that calls one tool makes two requests. Mine had 9,500 tokens in the first and 10,000 in the second, so 19,500 together.

^ What you get after one run with two requests
| Where you read it | Input | Reads | Covers |
|---|---|---|---|
| Anthropic `tool_runner`, last message | 300 | 8,500 | last request |
| Google automatic function calling, the response | 10,000 | 8,500 | last request |
| Instructor on Anthropic, after one retry | 1,300 | 16,500 | both |
| LangChain `create_agent`, last message | 10,000 | 8,500 | last request |
| LangChain `UsageMetadataCallbackHandler` | 19,500 | 16,500 | both |
| LiveKit `session.usage` | 19,500 | 16,500 | both |
| OpenAI Agents `context_wrapper.usage` | 19,500 | 16,500 | both |
| OpenAI Agents `raw_responses[-1].usage` | 10,000 | 8,500 | last request |
| Pydantic AI `result.usage` | 19,500 | 16,500 | both |
| Pydantic AI, last `ModelResponse.usage` | 10,000 | 8,500 | last request |

You need both numbers, for different things. The sum is how many tokens you sent. The last request is how full the context window was. Use the sum for a "context 80% full" warning and it goes off far too early, because the same history is in there once per request.

- **Instructor surprised me.** The object looks like a normal Anthropic usage, but after a retry it [holds the running total](https://github.com/567-labs/instructor/blob/v1.18.0/instructor/v2/core/usage.py#L69). `input_tokens` still leaves out the cache.
- **The next user message** starts from zero in OpenAI Agents and Pydantic AI, even if you pass the history along. In Pydantic AI you can hand the same `RunUsage` to every run with `usage=`. LiveKit's `session.usage` keeps counting: 29,500 after my second message.
- **Google and the Anthropic runner** give you only the last request. With the runner, loop over it and add up each message. With Google's automatic calling, the first request's count isn't in the usage of the response you get.

## Streams can lose the count completely

I ran the streams again and left every "include usage" option alone. My `base_url` isn't OpenAI's, like with any proxy or compatible endpoint:

^ Input tokens reported for the same 9,500, OpenAI Chat format, default options
| Library | It says | Fix |
|---|---|---|
| LangChain | nothing, `usage_metadata` is `None` | `ChatOpenAI(stream_usage=True)` |
| LiteLLM | no usage on the chunks | `stream_options={"include_usage": True}` |
| LiveKit | 9,500 | |
| OpenAI Agents | **0** | `ModelSettings(include_usage=True)` |
| OpenAI SDK | nothing | `stream_options={"include_usage": True}` |
| Pydantic AI | 9,500 | |

LangChain and OpenAI Agents do ask for it by default when they talk to OpenAI directly, so this shows up the day you put a gateway in between. OpenAI Agents through LiteLLM also gave me 0 for Claude and Gemini until I set the option. A zero is worse than nothing, because it goes into your average.

LiteLLM has one more. If you rebuild the answer with `stream_chunk_builder` and there was no usage, it counts for itself. I got 8 for my one-word test message, and nothing about the cache.

And one for Claude behind a proxy. Anthropic's stream reports usage at the start and again at the end, and [the docs](https://platform.claude.com/docs/en/build-with-claude/streaming) show the end event both with and without the input counts. LangChain [only uses the end](https://github.com/langchain-ai/langchain/blob/langchain-anthropic%3D%3D1.9.3/libs/partners/anthropic/langchain_anthropic/chat_models.py#L2702-L2704). When my fake server left the input out of it, LangChain said 0. LiteLLM, Pydantic AI and the SDK's own `messages.stream()` still got it right.

## A function that doesn't care who counted

[cached_token_counts.py](/notes/cached_token_counts.py) takes any of these objects and gives you three numbers that don't overlap:

```python one shape for all of them
from cached_token_counts import split_input

counts = split_input(response.usage_metadata)     # or .usage, or a dict
counts.total    # 9500
counts.new      # 1000
counts.read     # 8000
counts.write    # 500, or None if the library doesn't report it
```

It recognises the library by its field names, so you don't have to pass one in. For several requests, add them:

```python every request of an Anthropic tool run
total = None
for message in runner:
    counts = split_input(message.usage)
    total = counts if total is None else total + counts
```

If the cached part is bigger than the total, it raises, usually because somebody passed Anthropic numbers under an OpenAI name. Gemini is special: with Google Search on, it [can report more cached tokens than prompt](https://github.com/langchain-ai/langchain-google/blob/libs/genai/v4.6.1/libs/genai/langchain_google_genai/chat_models.py#L3428-L3431), says the LangChain source. On Google's own object I drop the cached count like they do. The same answer through LiteLLM or Pydantic AI still raises.

[The tests](/notes/cached_token_counts_test.py) run it on fixed blocks and on the real objects from every library you have, 44 checks across my two environments. I also broke the function in 14 ways, and the tests failed each time.

If you send numbers to a tracing tool, check what it expects. [OpenTelemetry](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/model/gen-ai/registry.yaml#L341) says `gen_ai.usage.input_tokens` should include cached tokens. [Langfuse](https://langfuse.com/docs/observability/features/token-and-cost-tracking#usage-details-contract) wants the opposite in `usage_details`: parts that don't overlap. That's `total` for the first and `new` for the second.

## What I didn't check

- **A real API.** The usage blocks are made up and follow the documented shapes. This shows what libraries do with the numbers, and says nothing about what a provider sends you today. For LiveKit I used the LLM classes that come with `livekit-agents`, pointed at my fake server.
- **Libraries I only read.** The [LiveKit plugin for Claude](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-plugins/livekit-plugins-anthropic/livekit/plugins/anthropic/llm.py#L397) and [Vercel's AI SDK 7.1.20](https://github.com/vercel/ai/blob/ai%407.1.20/packages/anthropic/src/convert-anthropic-usage.ts) also add reads and writes to the input. [LangChain for Gemini](https://github.com/langchain-ai/langchain-google/blob/libs/genai/v4.6.1/libs/genai/langchain_google_genai/chat_models.py#L3420) leaves the cache inside.
- **Compaction in Claude.** The top-level counts [leave out the compaction step](https://platform.claude.com/docs/en/build-with-claude/compaction-threshold), and you have to add up `usage.iterations`. My function doesn't do that.
- **Tool tokens in Gemini.** Google counts them in a separate field. LiteLLM, Pydantic AI and OpenAI Agents through LiteLLM add them to the input, and so does my function. The raw `prompt_token_count` doesn't have them.
- **Output and reasoning tokens, Bedrock, and every other version.** Run the script after an upgrade. It takes about ten seconds.

## Quick answers

### Does LangChain's usage_metadata include cached tokens?

Yes. `input_tokens` in `usage_metadata` includes cache reads and writes, for Claude as well as OpenAI. The unchanged Anthropic numbers are still in `response_metadata["usage"]` if you didn't stream, and there `input_tokens` leaves them out.

### Does LiteLLM's prompt_tokens include cache_read_input_tokens?

Yes, with `litellm.completion()`. [Their docs](https://docs.litellm.ai/docs/completion/prompt_caching) say it covers "cache-miss and cache-hit input tokens", and in my run the writes were in there too. With `litellm.anthropic.messages` you get Anthropic's own numbers, where the cache isn't included.

### Does Pydantic AI count cached tokens in input_tokens?

Yes, for every provider, and [its docs say so](https://pydantic.dev/docs/ai/api/pydantic-ai/usage/). Don't read `usage.details` for this: with Claude it has a second `input_tokens` in it, and that one is Anthropic's.

### How do I calculate the cache hit rate?

Cache reads divided by all input tokens. On the raw Anthropic SDK, add reads and writes to `input_tokens` first, or you can end up above 100%. For my example it's 8,000 of 9,500, so 84%.

## Sources

- [Claude docs: prompt caching, tracking cache performance](https://platform.claude.com/docs/en/build-with-claude/prompt-caching#tracking-cache-performance)
- [Claude docs: streaming](https://platform.claude.com/docs/en/build-with-claude/streaming)
- [Claude docs: threshold compaction and usage](https://platform.claude.com/docs/en/build-with-claude/compaction-threshold)
- [OpenAI docs: prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)
- [Google: GenerateContent API reference, UsageMetadata](https://ai.google.dev/api/generate-content)
- [LangChain source, langchain-anthropic 1.9.3: usage metadata](https://github.com/langchain-ai/langchain/blob/langchain-anthropic%3D%3D1.9.3/libs/partners/anthropic/langchain_anthropic/chat_models.py#L3745)
- [LangSmith docs: cost tracking and usage fields](https://docs.langchain.com/langsmith/cost-tracking)
- [LiteLLM 1.115.0 source: Anthropic usage](https://github.com/BerriAI/litellm/blob/v1.115.0/litellm/llms/anthropic/chat/transformation.py#L3389)
- [LiteLLM docs: prompt caching](https://docs.litellm.ai/docs/completion/prompt_caching)
- [LiteLLM docs: usage when streaming](https://docs.litellm.ai/docs/completion/usage)
- [OpenAI Agents SDK docs: usage](https://openai.github.io/openai-agents-python/usage/)
- [OpenAI Agents SDK 0.30.0 source: include_usage default](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/models/chatcmpl_helpers.py#L76)
- [Pydantic AI docs: usage](https://pydantic.dev/docs/ai/api/pydantic-ai/usage/)
- [LiveKit Agents 1.9.7 source: CompletionUsage](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/llm/llm.py#L38)
- [Instructor 1.18.0 source: usage across retries](https://github.com/567-labs/instructor/blob/v1.18.0/instructor/v2/core/usage.py#L69)
- [OpenTelemetry: GenAI attributes](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/model/gen-ai/registry.yaml#L341)
- [Langfuse docs: token and cost tracking](https://langfuse.com/docs/observability/features/token-and-cost-tracking)
- [NVIDIA AIPerf: vendor usage field reference](https://docs.nvidia.com/aiperf/reference/vendor-usage-field-reference)
- [PostHog Python SDK, pull request 369](https://github.com/PostHog/posthog-python/pull/369)
