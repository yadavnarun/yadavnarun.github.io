---
name: Trimming history without breaking tool calls
kind: Experiment
short: I ran every window size through eight history trimmers. Some send a tool result without its call, one hides half of a parallel call, and the usual fix can hand you an empty list.
metaTitle: Trim Chat History Without Breaking Tool Calls (Tested)
metaDesc: Every window size through LangChain, LiteLLM, OpenAI Agents, Pydantic AI and LiveKit trimmers. What breaks tool calls, plus a checker and a safe trimmer.
h1: How to trim chat history without breaking tool calls
published: 2026-12-26
updated: 2026-12-26
order: 38
group: Engineering
services: llm-application-development, ai-automation
related: llm-failover-lost-tool-calls, llm-stream-cut-off-no-error, mcp-tool-timeout, whatsapp-bot-wait-time-multiple-messages, user-closes-chat-does-ai-agent-keep-running, no-low-surrogate-in-string-surrogates-not-allowed-llm-api
---

Cut the history at a user message, never at a message count. A cut by count can keep a tool result and lose its call, and the provider answers with a 400. In LangChain that means `trim_messages(..., start_on="human")`. It has one trap: inside a long agent turn it can return an empty list. So when the newest turn doesn't fit, keep its question plus the last complete tool steps.

## Eight trimmers, every window size

I made up four healthy histories: one call per turn, two parallel calls per turn, a chain of three calls, and one caught in the middle of an agent loop, where the last thing in it is a tool result. Then I ran every window size from 1 up to one less than the full history through each trimmer, and counted three kinds of damage:

- **Rejected:** a result without its call, or a call without its result.
- **Half a parallel call:** the pairs match, but the model made two calls together and only one is left.
- **Question gone:** the user message the agent is working on isn't in the list any more.

^ Damaged windows out of all windows tried, on the four healthy histories
| Trimmer | Windows | Rejected | Half a parallel call | Question gone |
|---|---|---|---|---|
| LangChain `ClearToolUsesEdit`, keep=n | 13 | 0 | 0 | 0 |
| LangChain `SummarizationMiddleware`, keep n messages | 37 | 0 | 0 | 7, but the summarizer still sees it (not with long results, see below) |
| LangChain `trim_messages`, defaults | 37 | **13** | 0 | 7 |
| LangChain `trim_messages`, `start_on="human"` | 37 | 0 | 0 | **7, all empty lists** |
| LiteLLM `trim_messages`, n tokens | 556 | **326** | 0 | 137 |
| LiveKit `ChatContext.truncate` | 40 | 0 | 0 | **8, all empty lists** |
| OpenAI Agents SDK, `SessionSettings(limit=n)` | 37 | 0 | **3** | 8 |
| Plain `messages[-n:]`, Anthropic shape | 34 | **10** | 0 | 6 |
| Plain `messages[-n:]`, OpenAI Chat shape | 37 | **13** | 0 | 7 |
| Plain `messages[-n:]`, OpenAI Responses shape | 40 | **16** | 0 | 8 |
| Pydantic AI, `messages[-n:]` in `ProcessHistory` | 34 | 0 | 0 | 6 |
| `trim()` from this note, all three shapes | 111 | 0 | 0 | 0 |

Don't read the counts as failure rates. The histories have 9 to 13 messages, so the windows are tiny, and LiteLLM counts tokens where the others count messages. What matters is which columns are zero. The LangChain defaults row has been [an open issue](https://github.com/langchain-ai/langchain/issues/33245) since October 2025. The versions are at the bottom.

## What the provider rejects

Anthropic writes the rule down. Results ["must immediately follow their corresponding tool use blocks"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls), all of them in the next message. The [troubleshooting page](https://platform.claude.com/docs/en/agents-and-tools/tool-use/troubleshooting-tool-use) lists `tool_use ids were found without tool_result blocks immediately after` under errors at request time. The cause is a missing result, or text in front of the result in the same user message.

OpenAI's guide only says ["return a result for each call"](https://developers.openai.com/api/docs/guides/function-calling). I found no page there that spells out the error, so these come from people who hit it:

- Chat Completions: [`An assistant message with 'tool_calls' must be followed by tool messages responding to each 'tool_call_id'`](https://github.com/pydantic/pydantic-ai/issues/3197)
- Responses, result without call: [`400 No tool call found for function call output with call_id ...`](https://community.openai.com/t/1142327)
- Responses, call without result: [`No tool output found for function call ...`](https://community.openai.com/t/1245970)

I didn't send anything to a real API. "Rejected" in my table means the list breaks these rules.

## What nobody rejects

This one gets through, so you won't see it in your error logs. The OpenAI Agents SDK takes the last n stored items and then [removes calls and results that lost their partner](https://github.com/openai/openai-agents-python/issues/4322). In the Responses format every call is its own item, so a cut can land between two parallel calls:

```diagram Two parallel calls, SessionSettings(limit=4)
 stored:   ... user | call c | call d | result c | result d | assistant
                               └──────────── last 4 items ────────────┘
 repaired:                     call d |            result d | assistant
```

A perfectly valid request, about a turn that never happened. The model called two tools and now sees one. If that was "look up two orders", the other order is just missing. My guess is that a model in that spot may repeat the call or talk about only one order, but I didn't run a model, so treat that as a guess.

The same SDK has a second cut to worry about. With a reasoning model, the call also needs [the reasoning item that came with it](https://developers.openai.com/api/docs/guides/function-calling). When I added reasoning items, 9 of 40 windows sent a call whose reasoning had been cut off. The SDK's [Sessions guide](https://github.com/openai/openai-agents-python/blob/main/docs/sessions/index.md#limiting-retrieved-history) says the API can reject that. The maintainers [decided in December](https://github.com/openai/openai-agents-python/issues/5507) not to repair it automatically, since the SDK can't always tell which items belong together. Their guide has a callback that starts at the first user message. With it I got 0 bad windows, and an exception in 23 of 40, whenever no user message was in reach. That's on purpose: it tells you the limit is too small.

## The usual fix has a hole

`start_on="human"` works because a user message is never in the middle of a call. But look at an agent in the middle of a long turn:

```diagram Inside the agent loop
 user | assistant | user | call a | result a | calls b, c | result b | result c | call d | result d
                     ▲
                     the last place start_on="human" may start
```

Any window that doesn't reach back to that question has no user message in it, so LangChain drops everything. 7 of the 9 window sizes gave me `[]`. With `include_system=True` you'd have the system prompt and nothing else. LiveKit's `truncate` did the same in 8 of 10, because it removes leading calls and results until it finds a normal message.

`SummarizationMiddleware` has the same hole one step later. Before it summarizes, it cuts its own input to 4,000 tokens with `start_on="human"`. With short tool results the summarizer saw the question in all 7 windows. With results of 18,600 characters it wasn't called at all in 5 of 7, and the "summary" was `Previous conversation was too long to summarize.` The limit is a setting, `trim_tokens_to_summarize`.

If you trim once per user message, you'll never see this. If you trim before every model call, one turn with enough tool calls gets you there.

## Three more traps

**LangChain's own example breaks on parallel calls.** The [short-term memory page](https://docs.langchain.com/oss/python/langchain/short-term-memory) keeps the first message plus the last 3 or 4, depending on whether the count is even. I put it in a real `create_agent` with a fake model and four user messages. With one call at a time it was fine, 0 of 8 requests broken, and chains were fine too. With two calls at once, 3 of 8 were broken, starting with the third request. The even/odd trick only works while calls and results alternate. The page does warn you to check that the history is valid, one section further down.

**LiteLLM can cut holes.** Its `trim_messages` goes from new to old, shortens what doesn't fit, skips it if that didn't help, and carries on with older messages. So you can lose a call from the middle and keep what's around it. It also shortens tool results: `order 1042: shipped on Monday, two parcels, ...` came out as `order .. first`. The pairing is fine there, the data isn't. LiteLLM has a [separate clean-up](https://docs.litellm.ai/docs/completion/message_sanitization) behind `litellm.modify_params = True`. The docs say it only runs for Claude models so far. I didn't run it.

**Trimming doesn't heal.** If a tool crashed and its call never got a result, the history is broken before you trim it. I tried three of those. LangChain, LiveKit, LiteLLM and plain slicing, with the settings in the table, passed the damage on in most windows. (LiveKit has a later step that drops lonely halves while it builds the request. I read that part and didn't run it.) The OpenAI Agents SDK removed the lonely call. Pydantic AI [fills in an "interrupted" result](https://pydantic.dev/docs/ai/core-concepts/message-history/), or raises when the user has already moved on.

## A checker and a trimmer you can copy

[trim_tool_history.py](/notes/trim_tool_history.py) is one file without dependencies. It reads OpenAI Chat, OpenAI Responses and Anthropic messages, as dicts or SDK objects. LangChain messages go through `convert_to_openai_messages()` first, otherwise you get an error that says so.

```python use it
from trim_tool_history import check, trim

check(messages)
# [{'problem': 'result without call', 'id': 'call_7', 'index': 0}]

if len(messages) > 80:
    messages = trim(messages, 40)
```

You can also point it at a saved request: `python3 trim_tool_history.py request.json`.

What `trim()` does:

1. It refuses a history that's already broken, and says where.
2. It starts at the oldest user message that fits. A turn stays whole, so parallel calls and reasoning items stay together.
3. If the newest turn alone is too big, it keeps the question and as many of the last complete steps as fit.
4. It always keeps at least one step. So the result can be bigger than your limit if one step is. System messages at the top also stay, and don't count. Check the size if the limit is a hard one.

Pass `size=` to measure tokens instead of messages. The [tests](/notes/trim_tool_history_test.py) try 23,518 windows on 900 made-up histories and judge them without using `check()`. I also broke the trimmer in 15 ways on purpose, and the tests caught all 15.

Put `check()` right before the request, whatever trimmer you use. A line in your log with the message index beats a 400 with an id in it.

## Pairs are fine and it still fails

Newer models also look at what came before their own reasoning, and every trim changes that.

- **Claude:** on Opus 5.6, Sonnet 5.6 and some others, a thinking block you send back after cutting earlier messages [gives a 400](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/prefix-checks): `The block is bound to a different conversation`. That page has the list of models. Anthropic says to [remove the thinking from the turns you kept, or send `"drop_block"`](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/change-tools-or-instructions#trim-or-summarize-older-turns). `"drop_block"` is a beta setting.
- **OpenAI:** newer models [drop the reasoning items](https://developers.openai.com/api/docs/guides/keep-prefix-unchanged) that come after the change. The page mentions no error. It says the model may have to redo some reasoning, and that the answers can get worse if it can't.

My `trim()` leaves thinking blocks alone, so on those Claude models you need one of the two. And don't let it cut inside a turn there: while you're returning tool results, Anthropic wants [every thinking block of the turn in progress](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/blocks#send-thinking-blocks-back), and step 3 above removes some. So with thinking on, trim between turns, and in the loop clear old results instead.

Every new cut makes the thinking you kept invalid again, so Anthropic's advice is to ["cut rarely, in large steps"](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/change-tools-or-instructions#trim-or-summarize-older-turns). A cut can also [cost you the prompt cache](https://developers.openai.com/api/docs/guides/keep-prefix-unchanged) from that point on. That's why the example above waits for 80 messages and then goes down to 40, and doesn't shave one off every turn.

If old tool results are what fills your window, you don't have to delete messages at all. Blank the results and keep the pairs. Anthropic can do that on its side with [context editing](https://platform.claude.com/docs/en/build-with-claude/context-editing) (also a beta), which doesn't count as a change for the thinking check. LangChain's `ClearToolUsesEdit` does it in your code, so there it's a change like any other.

## What I didn't check

- No model saw any of this. I counted broken lists, not bad answers.
- The histories are small and made up. Other shapes can fail in other ways.
- One version each: langchain-core 1.9.6, langchain 1.7.1, litellm 1.115.0, livekit-agents 1.9.7, openai-agents 0.30.0, pydantic-ai 2.84.0.
- For the loop history I resumed the OpenAI Agents SDK with an empty input. Normally the limit applies when a run starts, so you'd rarely get there. That's where 1 of its 3 half calls and all 8 lost questions come from.
- The checker doesn't know Gemini, or tools the provider runs itself, like web search. The header of the file lists the rest.
- If you put new user text in the same Anthropic message as a tool result, `trim()` doesn't see it as a question and can cut it.

[trimmer-window-sweep.py](/notes/trimmer-window-sweep.py) prints the table and the window counts in the text, and skips what you don't have installed. Put it next to `trim_tool_history.py`, the command is in the first lines. Add `-v` to see each history separately.

## Quick answers

### Why do I get "tool_use ids were found without tool_result blocks" after trimming?

A call is in the history and its result isn't in the very next message, or there's text in front of the result. The trimmer may have kept the start of the history and cut the end, or a tool crashed and never wrote its result. If you cut old messages from the front, you get the opposite: a result whose call is gone.

### Is start_on="human" enough in LangChain?

Between turns, yes: 0 of 28 windows broke in my three histories that end with a user message. Inside an agent loop it can return an empty list, so check for that before you call the model. If the history can end on an unanswered call, add `end_on=("human", "tool")`. That still doesn't catch a parallel call with only one of two results.

### Can I just delete the orphaned tool result?

That satisfies the pairing rule again. But if it belonged to a parallel call, delete the whole group, calls and results. Otherwise the model sees half of what it did.

## Sources

- [Anthropic: Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- [Anthropic: Troubleshooting tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/troubleshooting-tool-use)
- [Anthropic: Prefix checks on thinking blocks](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/prefix-checks)
- [Anthropic: Trim or summarize older turns](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/change-tools-or-instructions#trim-or-summarize-older-turns)
- [Anthropic: Context editing](https://platform.claude.com/docs/en/build-with-claude/context-editing)
- [OpenAI: Function calling](https://developers.openai.com/api/docs/guides/function-calling)
- [OpenAI: Keep the prefix unchanged](https://developers.openai.com/api/docs/guides/keep-prefix-unchanged)
- [OpenAI Agents SDK: Sessions, limiting retrieved history](https://github.com/openai/openai-agents-python/blob/main/docs/sessions/index.md#limiting-retrieved-history)
- [OpenAI Agents SDK issue 5507: a session limit cuts inside a response](https://github.com/openai/openai-agents-python/issues/5507)
- [OpenAI Agents SDK issue 4322: unmatched function_call_output](https://github.com/openai/openai-agents-python/issues/4322)
- [Anthropic: Thinking blocks reference](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/blocks)
- [LangChain docs: Short-term memory](https://docs.langchain.com/oss/python/langchain/short-term-memory)
- [LangChain issue 33245: trim_messages returning invalid history](https://github.com/langchain-ai/langchain/issues/33245)
- [LiteLLM docs: Message sanitization](https://docs.litellm.ai/docs/completion/message_sanitization)
- [Pydantic AI docs: Messages and chat history](https://pydantic.dev/docs/ai/core-concepts/message-history/)
