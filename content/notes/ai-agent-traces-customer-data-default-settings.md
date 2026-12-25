---
name: Your traces are a second copy of the chat
kind: Experiment
short: Which agent libraries send customer messages and tool data out in their traces by default, where they send them, and the exact setting that stops it.
metaTitle: Do AI Agent Traces Store Customer Data? Defaults by Tool
metaDesc: I caught what five agent libraries send in traces and read the docs of nine more. What's on by default, where it goes, and how to turn content off.
h1: Do AI agent traces store customer conversations by default, and where do they go?
published: 2026-12-26
updated: 2026-12-26
order: 46
group: Engineering
services: llm-application-development, architecture-review, ai-automation
related: agent-tests-that-pass-without-testing, opentelemetry-failed-to-detach-context-llm-streaming, questions-to-ask-ai-consultant, zero-data-retention-features-that-still-store-data, mask-customer-data-before-llm-what-gets-through, delete-customer-data-from-ai-agent-what-stays, ai-agent-shows-wrong-customer-data
---

Often yes. Of the five agent libraries I tested, one traces from the first run: the OpenAI Agents SDK, which sends tool arguments and results to OpenAI. The other four send nothing until tracing is switched on, and then they include the whole conversation unless you say no. Each has a setting that removes the content. In two of them, customer text still got out through error messages.

## What I caught

I ran one made-up support chat through each library, with a different marker word in the system prompt, user message, tool arguments, tool result and reply. Then I looked for those words in what the library tried to send. The model and the trace collector were both fakes on my laptop, and the internet was blocked.

^ Tested 25 December 2026, Python, dummy keys. "Everything" means all five places listed above.
| Library | Tracing on by default? | Where it goes | What was in it | Turns the content off |
|---|---|---|---|---|
| LangChain 1.7.1 with LangSmith 0.18.3 | No. A key alone sent nothing, `LANGSMITH_TRACING=true` starts it | `api.smith.langchain.com` | Everything | `LANGSMITH_HIDE_INPUTS=true` and `LANGSMITH_HIDE_OUTPUTS=true` |
| LiteLLM 1.115.0, `langsmith` callback | No, you add a callback | The service behind the callback, here `api.smith.langchain.com` | Everything | `litellm.turn_off_message_logging = True` |
| LiveKit Agents 1.9.7, your own backend | No. It starts with `set_tracer_provider()`, or when your app already has a global OpenTelemetry provider | Wherever your exporter points | Everything | `set_tracer_provider(..., allow_pii=False)` |
| OpenAI Agents SDK 0.30.0 | **Yes** | `api.openai.com` | Tool arguments and results. With a Chat Completions model: everything | `OPENAI_AGENTS_TRACE_INCLUDE_SENSITIVE_DATA=false` |
| Pydantic AI 2.84.0 | No, you call `Agent.instrument_all()` | Wherever your exporter points | Everything | `InstrumentationSettings(include_content=False)` |

With the setting in the last column, all five marker words were gone, in every library.

Careful with LiveKit if your app already uses OpenTelemetry. It picks up the app's global provider by itself, and my trace had everything in it without a single LiveKit tracing call. The docs give `LIVEKIT_TELEMETRY_ALLOW_PII=0` for that case. In my run it changed nothing, because [the filter](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/telemetry/traces.py) is only added by `set_tracer_provider()` or by the LiveKit Cloud uploader, and I had neither. So call `set_tracer_provider(..., allow_pii=False)` yourself.

None of this is hidden. OpenAI's docs say [tracing is enabled by default](https://github.com/openai/openai-agents-python/blob/v0.30.0/docs/tracing.md) and that sensitive data is included by default. LiveKit's say [exporters receive the full span](https://docs.livekit.io/testing/observability/tracing/) by default. A trace without the conversation is much less useful for debugging, so I get why. You just have to know that it's a copy.

## Two things about the OpenAI row

**The trace goes to OpenAI even when the model doesn't.** In my run the model was on 127.0.0.1, and the SDK still tried to reach `api.openai.com` with the trace. So if you run the Agents SDK on another provider and `OPENAI_API_KEY` happens to be set, check this. Without a key it [skips the export](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/tracing/processors.py) and logs a warning.

**"Not in the trace" isn't "not stored".** With the default Responses API the user's message wasn't in the trace. A response ID was. And OpenAI's API itself keeps response data for [at least 30 days by default](https://developers.openai.com/api/docs/guides/your-data), unless you send `store=false` or your organisation has Zero Data Retention. Even with `store=false`, the same page says abuse monitoring logs can hold prompts and responses for up to 30 days. All of that is separate from tracing, so check both. With Zero Data Retention, the docs say, tracing isn't available at all.

`OPENAI_AGENTS_DISABLE_TRACING=1` turns the whole thing off. With it, my collector got nothing.

## What still gets out with content off

I ran it again with content off, a marker in the metadata, and something failing with customer data in the error text. For most libraries that was a tool raising `no customer named ...`. LiteLLM doesn't run tools, so there the model provider returned an error that quoted the request.

^ Content switched off with the settings from the first table
| Library | Metadata you attach | Error text |
|---|---|---|
| LangChain with LangSmith | sent | **sent** |
| LiteLLM, `langsmith` callback | my test key wasn't sent, with or without the setting | **sent** |
| LiveKit Agents | sent | not sent |
| OpenAI Agents SDK | sent | not sent |
| Pydantic AI | sent | not sent |

Metadata makes sense, because you chose to put it there. So don't put a phone number in it. Use an internal ID.

The error one is easy to miss. `ValueError: no customer named Priya` is a normal line of Python, and LangSmith gets it with the full traceback. The two settings are called hide *inputs* and hide *outputs*, and an error is neither. LangSmith's [anonymizer](https://docs.langchain.com/langsmith/redact-secrets) does cover errors. This passed my test with nothing left in the trace:

```python LangSmith with inputs, outputs, metadata and errors hidden
from langsmith import Client, tracing_context

client = Client(hide_inputs=True, hide_outputs=True, hide_metadata=True,
                anonymizer=lambda d: {k: "hidden" for k in d})

with tracing_context(client=client):
    agent.invoke({"messages": [("user", text)]})
```

You lose the error message too, so log your own error code next to it. (The docs say the anonymizer is skipped when inputs or outputs are hidden. In 0.18.3 it still ran on the error.)

For LiteLLM I found no setting for this. [The callback](https://github.com/BerriAI/litellm/blob/v1.115.0/litellm/integrations/langsmith.py) copies the error string as it is. Using `litellm.success_callback = ["langsmith"]` instead of `litellm.callbacks` kept it in, because then failed calls aren't sent at all. I only tested the LangSmith callback, and LiteLLM has dozens, so test the one you use.

## Nine more, from their docs

I didn't run these. I read the docs, and the source for Google ADK, on 25 December 2026.

^ Read, not tested
| Tool | Tracing on by default? | Prompts and tool data included? | The setting |
|---|---|---|---|
| [Claude Agent SDK](https://code.claude.com/docs/en/monitoring-usage) | No, `CLAUDE_CODE_ENABLE_TELEMETRY=1` plus an exporter. Traces also need `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1` | No | Leave the `OTEL_LOG_*` variables unset, like `OTEL_LOG_USER_PROMPTS` and `OTEL_LOG_TOOL_DETAILS` |
| [CrewAI](https://docs.crewai.com/en/observability/tracing) | No. The first run in a terminal asks, and a yes is saved | Yes, once it's on | `CREWAI_TRACING_ENABLED=false` |
| [Google ADK for Python](https://github.com/google/adk-python/blob/v2.17.1/src/google/adk/telemetry/context.py) 2.17.1 | Spans are made, but they need an exporter to leave | Yes | `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` |
| [Haystack](https://docs.haystack.deepset.ai/docs/tracing) | Needs a tracing backend | No | Leave `HAYSTACK_CONTENT_TRACING_ENABLED` unset |
| [Microsoft Agent Framework](https://learn.microsoft.com/en-us/agent-framework/agents/observability), Python | Yes, but exporters aren't included | No | Leave `ENABLE_SENSITIVE_DATA` unset |
| [OpenInference](https://arize-ai.github.io/openinference/spec/configuration/trace-config.html), used with Phoenix and Langfuse | You add it | Yes | `OPENINFERENCE_HIDE_INPUTS=true` and `OPENINFERENCE_HIDE_OUTPUTS=true` |
| [OpenLLMetry](https://github.com/traceloop/openllmetry/blob/main/packages/opentelemetry-instrumentation-openai/README.md), OpenAI package | You add it | Yes | `TRACELOOP_TRACE_CONTENT=false` |
| [Sentry](https://docs.sentry.io/concepts/key-terms/agent-tracing/) | Automatic for supported AI libraries in most SDKs | **Depends on the version** | `gen_ai` in `data_collection` (Python), `dataCollection.genAI` (JavaScript) |
| [Vercel AI SDK](https://ai-sdk.dev/docs/ai-sdk-core/telemetry) 7 | Yes, once you register a telemetry integration | Yes | `telemetry: { recordInputs: false, recordOutputs: false }` |

Sentry is a good example of why you should look again after an upgrade. Python SDK 2.x leaves prompts out unless you opt in, and 3.x includes them. JavaScript did the same between 10.x and 11.x. On the older versions, setting *any* `data_collection` option also turns prompt recording on. Vercel's changed too: in [version 6](https://ai-sdk.dev/v6/docs/ai-sdk-core/telemetry) you switch it on per call, and the option is called `experimental_telemetry`.

CrewAI has a second thing called telemetry, which is on by default. Its [docs](https://docs.crewai.com/en/telemetry) say that one doesn't collect prompts or responses unless you enable `share_crew`.

And LiveKit has a second path as well. If your project has Agent observability turned on in LiveKit Cloud, [a session uploads everything by default](https://docs.livekit.io/reference/agents/session-recording-options/): audio, transcripts, traces and logs. `allow_pii=False` doesn't change that one. `session.start(record=False)` does. LiveKit's own [PII redaction](https://docs.livekit.io/testing/observability/insights/) is off by default, and the data is deleted after 30 days. I couldn't test any of that without a cloud project, and I don't know what a new project starts with.

## Fail the build when it leaks

A setting can get lost in a new deployment, and a default can change under you. So test for the words, not for the setting. [trace_canary.py](/notes/trace_canary.py) is a small collector that plants random marker words and fails if one comes back:

```python the idea
from trace_canary import Collector

with Collector() as c:
    point_your_exporter_at(c.url)
    run_your_agent(user=c.marker("user"), tool_result=c.marker("tool result"))
    flush_your_traces()
c.check()
```

[test_trace_privacy.py](/notes/test_trace_privacy.py) is a complete example for the OpenAI Agents SDK, fake model included. With the default settings, and then with content off:

```text python test_trace_privacy.py
AssertionError: customer text in trace data: [('reply', '/traces'), ('system', '/traces'), ('tool args', '/traces'), ('tool result', '/traces'), ('user', '/traces')]

OPENAI_AGENTS_TRACE_INCLUDE_SENSITIVE_DATA=false python test_trace_privacy.py
no customer text in the traces
```

Four things that make this test worth having:

- **It fails when no trace arrives.** An empty collector contains no customer data either. With tracing disabled you get `no trace arrived, so this test checks nothing`.
- **It fails when it can't read a body**, or when one is cut short. LangSmith's client compresses with zstd when the server offers it. Then a plain text search on the raw request finds nothing and looks great.
- **Fake the model over HTTP.** In the Agents SDK the model class makes its own spans. Replace that class with a stub and the spans you wanted to check never exist.
- **Add a failing tool.** That's where two of the five leaked. My example doesn't have one, because yours should raise the errors your tools really raise.

It finds plain text, gzip, zstd and base64. It won't find text that was cut up, translated or encrypted, and it only sees the exporter you point at it.

## Questions to ask before you buy an agent

Send these to whoever builds or hosts it:

1. Which tracing, logging and error tools receive data from this agent? Ask for names, including the ones the framework turns on by itself.
2. For each one: does it get message text, tool arguments, tool results, audio?
3. Which setting controls that, and what is it in production today? Ask for a screenshot or the config line.
4. In which region is it stored, for how long, and who can open it? LangSmith Cloud, for example, keeps a trace [14 or 180 days by default](https://docs.langchain.com/langsmith/usage-and-billing), depending on its tier.
5. If a customer asks for deletion, does that reach the traces?
6. What happens to error messages? Can you show me a trace of a failed tool call?
7. Is there an automatic test that fails when customer text shows up in a trace?
8. Is every one of these companies on the list of subprocessors we've been given?

Question 6 is my favourite, because the answer is a picture. This is engineering, not legal advice. What you're allowed to store, and what you have to tell people, is for your lawyer or privacy person.

If you need the content for debugging, you don't have to choose between all and nothing. Keep it on in testing with made-up data. In production keep it off, or send it to a backend you run yourself with a short retention.

## How I tested, and what I didn't

[trace-leak-probe.py](/notes/trace-leak-probe.py) runs the whole thing, skips what you haven't installed, and refuses to start while the internet is reachable. For the "where it goes" column it left each library's real address in place and gave it a local proxy that wrote down the hostname and refused.

That refusal check earned its place. My first firewall rule blocked DNS, so example.com failed and it looked fine. A connection to 1.1.1.1 still went through. The script now tries two IP addresses and a hostname, and stops if any of them answers.

- One version of each library, Python only, on a Mac. The Linux command in the script is untested.
- One short chat without streaming, images, audio or handoffs. Pydantic AI's `include_binary_content` and OpenAI's voice settings are separate switches that I didn't try.
- Metadata went in the normal place for each library. A custom span or your own log line sends whatever you put in it.
- Pydantic AI ran with OpenTelemetry packages 1.45.3 that I borrowed from another environment.
- I looked at traces. Your app's own logs are another copy.

## Quick answers

### Does LangSmith store my prompts?

Yes, once tracing is on. My trace had the system prompt, the user message, the tool call, its result and the reply. `LANGSMITH_HIDE_INPUTS=true` and `LANGSMITH_HIDE_OUTPUTS=true` remove those, but not error text or metadata.

### How do I stop the OpenAI Agents SDK from sending data to OpenAI?

Set `OPENAI_AGENTS_DISABLE_TRACING=1` to send no traces, or `OPENAI_AGENTS_TRACE_INCLUDE_SENSITIVE_DATA=false` to keep the traces without the content. If you use OpenAI's models, the requests themselves still go to OpenAI, and `store=false` only stops the stored copy of the response. Abuse monitoring logs are separate.

### Is masking the same as turning content off?

No. Masking looks for patterns, like an email address, and lets the rest through. Turning content off removes the text. Names and addresses are hard to catch with a pattern.

## Sources

- [OpenAI Agents SDK 0.30.0: tracing docs](https://github.com/openai/openai-agents-python/blob/v0.30.0/docs/tracing.md)
- [OpenAI Agents SDK 0.30.0: trace exporter source](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/tracing/processors.py)
- [OpenAI: data controls and retention by endpoint](https://developers.openai.com/api/docs/guides/your-data)
- [LangSmith: prevent logging of sensitive data](https://docs.langchain.com/langsmith/mask-inputs-outputs)
- [LangSmith: redact secrets, the anonymizer](https://docs.langchain.com/langsmith/redact-secrets)
- [LangSmith: data retention](https://docs.langchain.com/langsmith/usage-and-billing)
- [LiteLLM: logging and message redaction](https://docs.litellm.ai/docs/proxy/logging)
- [LiteLLM 1.115.0: LangSmith callback source](https://github.com/BerriAI/litellm/blob/v1.115.0/litellm/integrations/langsmith.py)
- [LiveKit: OpenTelemetry traces and allow_pii](https://docs.livekit.io/testing/observability/tracing/)
- [LiveKit: session recording options](https://docs.livekit.io/reference/agents/session-recording-options/)
- [LiveKit: agent insights, retention and redaction](https://docs.livekit.io/testing/observability/insights/)
- [Pydantic AI 2.84.0: InstrumentationSettings source](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/pydantic_ai_slim/pydantic_ai/models/instrumented.py)
- [Claude Code and Agent SDK: monitoring](https://code.claude.com/docs/en/monitoring-usage)
- [CrewAI: tracing](https://docs.crewai.com/en/observability/tracing)
- [CrewAI: telemetry](https://docs.crewai.com/en/telemetry)
- [Google ADK 2.17.1: telemetry settings source](https://github.com/google/adk-python/blob/v2.17.1/src/google/adk/telemetry/context.py)
- [Haystack: tracing](https://docs.haystack.deepset.ai/docs/tracing)
- [Microsoft Agent Framework: observability](https://learn.microsoft.com/en-us/agent-framework/agents/observability)
- [OpenInference: trace configuration](https://arize-ai.github.io/openinference/spec/configuration/trace-config.html)
- [OpenLLMetry: OpenAI instrumentation, privacy](https://github.com/traceloop/openllmetry/blob/main/packages/opentelemetry-instrumentation-openai/README.md)
- [Sentry: agent tracing, protecting sensitive data](https://docs.sentry.io/concepts/key-terms/agent-tracing/)
- [LiveKit Agents 1.9.7: tracer provider source](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/telemetry/traces.py)
- [Vercel AI SDK 7: telemetry](https://ai-sdk.dev/docs/ai-sdk-core/telemetry)
- [Vercel AI SDK 6: telemetry](https://ai-sdk.dev/v6/docs/ai-sdk-core/telemetry)
