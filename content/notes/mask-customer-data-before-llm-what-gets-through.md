---
name: What your PII masker lets through
kind: Experiment
short: I put made-up customers through LangChain's and LiteLLM's maskers and read what the model received. Which places and formats got through, what masking breaks, and a leak checker for your own agent.
metaTitle: Mask Customer Data Before the LLM: What Gets Through
metaDesc: I read the exact requests behind LangChain and LiteLLM masking. Tool data, spoken emails, names and Indian numbers got through. Leak checker included.
h1: Can you hide customer data from the AI, and what still gets through?
published: 2026-12-25
updated: 2026-12-25
order: 56
group: Engineering
services: llm-application-development, ai-automation, architecture-review
related: ai-agent-traces-customer-data-default-settings, zero-data-retention-features-that-still-store-data, parse-spoken-phone-number-double-triple-hindi, ai-phone-agent-last-four-digits-identify-caller, delete-customer-data-from-ai-agent-what-stays
---

Partly. Maskers catch a normally typed email or 16-digit card. In LangChain, the default settings only check user messages, so an email that comes back from a tool reaches the model untouched. With every switch on, tool-call arguments, the system prompt, older replies and older tool data still got through. So did names, addresses and spoken emails. Mask the whole request right before it's sent, and test it with planted values.

## Which places get checked

I gave an agent nine made-up email addresses, one for each place customer data can sit. The model was a fake server on my laptop that wrote down the exact JSON it received. The masker is LangChain's `PIIMiddleware`, with all five built-in types.

^ LangChain 1.7.1, Python. What the model received. "All on" means apply_to_output and apply_to_tool_results are true as well
| Where the email was | Default settings | All on |
|---|---|---|
| User message | masked | masked |
| Older user message, passed in as history | masked | masked |
| Tool result | **raw** | masked |
| The agent's own reply, sent back on the next turn | **raw** | masked |
| Tool-call arguments | **raw** | **raw** |
| System prompt | **raw** | **raw** |
| Older reply, passed in as history | **raw** | **raw** |
| Older tool-call arguments, passed in as history | **raw** | **raw** |
| Older tool result, passed in as history | **raw** | **raw** |

The tool result is the one I'd worry about first. A support agent looks up a customer, and the CRM answers with the full record. That's more personal data than the customer typed, and by default nobody checks it.

"Passed in as history" means your app loads old messages from its database and hands them over with the new one. In a saved LangGraph thread, user messages, tool results and replies are handled in the turn they happen, so there it's mostly the arguments.

LangChain says part of this itself. The [docs](https://docs.langchain.com/oss/python/langchain/middleware/built-in) say tool-call arguments aren't checked, and the [source](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/pii.py) says not to rely on the detectors as the sole safeguard. There are open issues for [arguments](https://github.com/langchain-ai/langchain/issues/42605) and [history](https://github.com/langchain-ai/langchain/issues/40704). The second one also reports old user messages getting through, and in 1.7.1 those came out masked. So check again after an upgrade.

### How a masked email comes back

If the masker hid the email, how can the model write it into a tool call? It reads the spelling your masker missed. Everything on, the customer says "Send it to asha dot rao at example dot com", and this is the second request:

```json what the model received, shortened
{"role": "user", "content": "Send it to asha dot rao at example dot com"}
{"role": "assistant", "tool_calls": [{"function": {"name": "send_receipt", "arguments": "{\"to\": \"asha.rao@example.com\"}"}}]}
{"role": "tool", "content": "sent"}
```

My fake model was told to write that address. A real one would very likely do the same, because that's its job here.

### The stream can look cleaner than the request

With everything on, LangChain's `stream_events(version="v3")` showed the tool arguments masked. The next request to the model had them raw. So don't check your masker by looking at the screen. Look at the request.

## Which formats get caught

Now only the user message, 26 ways to write something personal. LiteLLM's built-in content filter has no patterns on until you pick some, so I tried two sets: `email`, `credit_card` and `us_phone`, then all 55 patterns from its PII and payment card groups.

^ Made-up people, Stripe's published test cards. LangChain 1.7.1 with all types, LiteLLM 1.115.0 content filter
| What the customer wrote | LangChain | LiteLLM, 3 patterns | LiteLLM, 55 patterns |
|---|---|---|---|
| `asha.rao@example.com`, also in brackets | caught | caught | caught |
| `asha.rao @ example.com` | **through** | **through** | **through** |
| asha dot rao at example dot com | **through** | **through** | **through** |
| Email in a Hindi sentence, spaces around it | caught | caught | caught |
| Email touching a Hindi letter, before or after | **through** | **through** | **through** |
| 16-digit card: plain, single spaces, dashes | caught | caught | caught |
| 16-digit card with dots or double spaces | **through** | **through** | **through** |
| 15-digit Amex, plain or spaced | **through** | caught | caught |
| 19-digit UnionPay | **through** | **through** | caught, except the last digit |
| 16-digit card in Hindi digits | caught | **through** | **through** |
| `+1 202-555-0143` | **through** | caught | caught |
| `9876543210` | **through** | caught, as a US phone | caught, as a US phone |
| `+91 98765 43210` | **through** | **through** | **through** |
| Phone number said in words | **through** | **through** | **through** |
| Indian PAN, or 12 digits spaced like an Aadhaar | **through** | **through** | **through** |
| Name, in English or Hindi | **through** | **through** | **through** |
| `742 Maple Street` | **through** | **through** | caught |
| Flat 12B, Lotus Residency, 4th Cross | **through** | **through** | **through** |

To be fair to LangChain, it doesn't claim phones, names, addresses or IDs. Its types are email, card, IP, MAC address and URL, and you bring your own pattern for the rest. The Hindi one is a [known issue](https://github.com/langchain-ai/langchain/issues/40002): Python's `\b` sees no word boundary between ल and a. It isn't only Hindi, the reporter lists Chinese, Arabic and accented letters too.

**More patterns isn't simply better.** The 55 also changed four of my five harmless sentences. `Order 482917365` became `Order [US_SSN_NO_DASH_REDACTED]`, and a product code turned into an Indian passport. Your agent then can't find the order.

## The other tools I checked

^ Alphabetical. What each one does for the text going to the model
| Tool | What I found | How I know |
|---|---|---|
| LangChain for JavaScript, `piiMiddleware` | By default checks only the newest user message. Copies tool-call arguments over unchanged | Read [the source](https://github.com/langchain-ai/langchainjs/blob/8f3084a95d7bb1b0b384244728e517a3f3f4b366/libs/langchain/src/agents/middleware/pii.ts) |
| LiteLLM content filter | Checked all six places I tried: system prompt, history, arguments, tool results, replies, user | Ran it |
| LiteLLM with Presidio | Skips tool-call arguments unless you set `pii_entities_config`. The other five were checked | Ran it with a stand-in for Presidio, and it's in [the docs](https://docs.litellm.ai/docs/proxy/guardrails/pii_masking_v2) |
| LiveKit Agents 1.9.7 | Its PII redaction cleans stored session data and [doesn't affect live sessions](https://docs.livekit.io/testing/observability/pii-redaction). I found no masker for the model's input. You'd write one in `llm_node`. Its Deepgram options include `redact`, for the transcript itself, which I didn't test | Read |
| OpenAI Agents SDK 0.30.0 | No masker inside. `call_model_input_filter` lets you add one, and mine covered user text, arguments and tool results | Ran it |
| Presidio 2.2.366 | Has recognizers for PAN and Aadhaar, but [they're off by default](https://github.com/data-privacy-stack/presidio/blob/2.2.366/presidio-analyzer/presidio_analyzer/conf/default_recognizers.yaml). India is in the default phone regions | Read, not installed here |

One trap in the OpenAI SDK. An input guardrail that spots an email stops the run, but by default it runs [in parallel](https://github.com/openai/openai-agents-python/blob/v0.30.0/docs/guardrails.md) with the model. My detector took half a second. The run was stopped, and the model already had the raw message. With `run_in_parallel=False` it received nothing.

For names and addresses you need a detector that understands language, like Presidio, which loads a [spaCy model](https://github.com/data-privacy-stack/presidio/blob/2.2.366/presidio-analyzer/presidio_analyzer/conf/default.yaml) by default. That still isn't a guarantee, and [its README](https://github.com/data-privacy-stack/presidio/blob/2.2.366/README.MD) says so.

## What masking breaks

An agent that sends receipts needs the address. "Change my email from asha.rao@example.com to asha.new@example.com" is what the customer says. This is what the tool gets when the model copies what it can see:

^ LangChain strategies and my placeholder version. The model is scripted to copy both values into the tool call
| Strategy | Old address | New address |
|---|---|---|
| `redact` | `[REDACTED_EMAIL]` | `[REDACTED_EMAIL]` |
| `mask` | `asha.rao@****.com` | `asha.new@****.com` |
| `hash` | `<email_hash:f00fd4a8>` | `<email_hash:ead3afb5>` |
| Placeholders, turned back for this tool | `asha.rao@example.com` | `asha.new@example.com` |

With `redact`, the two addresses look the same. `mask` still tells the model the whole name before the @. And `hash` has no secret in it, so anyone with a list of addresses can look one up. I hashed a list of 100,000 made-up ones and found the right customer straight away.

And with `apply_to_output` on, the customer reads `[REDACTED_EMAIL]` in the answer too.

So use placeholders. The model sees `<EMAIL_ilnmjcpakdpk>`, and the tool gets the real thing:

```python with pii_placeholders.py
masker = Placeholders(PATTERNS, restore_for={"send_receipt"})
agent = create_agent(model, tools, middleware=[masker])        # last in the list
result = agent.invoke({"messages": [("user", text)]})
answer = masker.restore(result["messages"][-1].text, result["messages"])
```

[pii_placeholders.py](/notes/pii_placeholders.py) works at the last step, on the finished messages. All nine places from the first table came out masked. It doesn't touch tool definitions, so keep customer data out of those. A few things to know:

- **List the tools that may see real data.** Anything else gets the placeholder. Otherwise a tricked model could send the real address anywhere.
- **It only turns back values from the same conversation.** If someone types another customer's placeholder, it stays a placeholder.
- **Your saved conversation keeps the raw values.** That's where they're looked up. LangChain's own masker isn't clean there either: with everything on, the raw user message was still in the saved checkpoints.
- **Its patterns are wide.** They caught 21 of the 26 formats, but I wrote them with this list in front of me, so don't read that as a score. Names, addresses and the spoken phone number still got through. An 11-digit tracking number got masked for nothing, and so did a date with a time, `2026-12-03 10:30`. A listed tool gets the real one back, but the model can't read it.
- **A spoken email comes back spoken.** Your tool has to turn "at" and "dot" into an address. For numbers, I have [a parser](/notes/parse-spoken-phone-number-double-triple-hindi).
- A real model has to copy the placeholder exactly. I only tested with a scripted one.

The cheapest fix comes before all that: don't fetch it. If the agent needs the delivery date, the tool should return the delivery date and not the whole customer.

## Test your own agent

[pii_leak_check.py](/notes/pii_leak_check.py) is the fake model from this test, one file, no packages. You plant values, run your agent against it, and it tells you where each one arrived:

```python in your test
with LeakCheck() as check:
    user = check.plant("user text", "asha.rao@example.com")
    tool = check.plant("tool result", "meera.iyer@example.com")
    check.replies = [call_tool("find_customer", {"q": "Meera"}), "Done."]
    run_your_agent(base_url=check.url, text=user.text, tool_returns=tool.text)
    check.assert_clean()
```

Run it alone and you get a demo with an email-only masker:

```text python pii_leak_check.py
user text             masked
spoken email          LEAKED      user message, request 1
tool result           LEAKED      tool result, request 1
old tickets           NOT TESTED
```

The last line is why I wrote it. Every value travels with a harmless tag word. If the tag didn't arrive, the text never reached the model, and "no leak found" means nothing. That fails the test too. It also finds a value in another spelling, like a card with dots or a spoken email the model wrote out properly.

Got just a masking function? `python pii_leak_check.py yourfile:mask` runs it on the 26 formats and the five harmless sentences.

## Ask this before you buy

1. Show me the exact request the model gets after a customer lookup. Not the chat window, the request.
2. Which of these are masked: system prompt, history, tool results, tool-call arguments?
3. What happens with a spoken email, a name, an address, and numbers from our country?
4. Which tools get the real value back, and who decides that?
5. Is there a test that fails when a planted value reaches the model?

Masking also covers only this one path. The same text can sit in [your traces](/notes/ai-agent-traces-customer-data-default-settings), and the provider may keep [files, batches and more](/notes/zero-data-retention-features-that-still-store-data) even with zero data retention. Whether masked data still counts as personal data is a question for your lawyer. I'm only showing what arrived.

## Limits

- One version of each library, one short chat, on a Mac, with the internet blocked. LiteLLM published 1.115.1 the same day, and I didn't test that one.
- One example per format. This shows what can get through, not how often it does.
- Chat Completions only. My checker doesn't read the Responses API, images, PDFs or audio.
- For LiteLLM I ran the gateway's own masking code without starting the gateway. FastAPI wasn't installed, so I used a stand-in for its error class. My Presidio stand-in knew every planted email, so that row shows where it looks and nothing about how well Presidio detects.
- [pii-masker-probe.py](/notes/pii-masker-probe.py) repeats my LangChain, LiteLLM and OpenAI SDK runs, and refuses to start while the internet is reachable. [test_pii_leak_check.py](/notes/test_pii_leak_check.py) has 21 tests for the checker and the placeholders.

## Sources

- [LangChain docs: PII detection middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- [LangChain 1.7.1 source: pii.py](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/pii.py)
- [LangChain 1.7.1 source: the detectors](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/_redaction.py)
- [LangChain issue 42605: tool-call arguments](https://github.com/langchain-ai/langchain/issues/42605)
- [LangChain issue 40704: supplied history](https://github.com/langchain-ai/langchain/issues/40704)
- [LangChain issue 40002: non-ASCII neighbours](https://github.com/langchain-ai/langchain/issues/40002)
- [LiteLLM docs: built-in content filter](https://docs.litellm.ai/docs/proxy/guardrails/litellm_content_filter)
- [LiteLLM docs: Presidio masking](https://docs.litellm.ai/docs/proxy/guardrails/pii_masking_v2)
- [LiveKit docs: PII redaction](https://docs.livekit.io/testing/observability/pii-redaction)
- [OpenAI Agents SDK 0.30.0 docs: guardrails](https://github.com/openai/openai-agents-python/blob/v0.30.0/docs/guardrails.md)
- [Presidio 2.2.366: default recognizers](https://github.com/data-privacy-stack/presidio/blob/2.2.366/presidio-analyzer/presidio_analyzer/conf/default_recognizers.yaml)
- [Stripe docs: test card numbers](https://docs.stripe.com/testing)
