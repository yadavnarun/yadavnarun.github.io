---
name: What the model sees when a tool fails
kind: Experiment
short: I broke one tool call in six ways across eight agent setups and saved the exact text the model got. When the tool crashed, two of them handed it the made-up database password.
metaTitle: Agent Tool Raises an Error: What Does the Model See?
metaDesc: Crash, unknown tool, bad arguments: does the run die, and what text does the model get? Tested in LangChain, OpenAI Agents, Pydantic AI, LiveKit and MCP.
h1: Your agent's tool raised an error. Does the run die, and what does the model see?
published: 2026-12-26
updated: 2026-12-26
order: 43
group: Engineering
services: llm-application-development, ai-automation
related: langgraph-retry-policy-default-errors-tool-runs-twice, agent-tool-approval-unlisted-tools-run, mcp-tool-timeout, ai-agent-infinite-loop-default-step-limits, mcp-input-should-be-a-valid-list-json-string, agent-tool-return-value-python-repr-instead-of-json, ai-agent-overwrites-fields-with-null-strict-mode-optional-arguments, duplicate-tool-names-mcp-servers-which-one-runs
---

By default, an exception inside a tool ends the run in LangChain, LangGraph and Pydantic AI. OpenAI Agents (0.30.0), LiveKit and the MCP Python SDK (2.4.1) send the model a generic sentence. The Anthropic and Google SDK loops send it the full exception text, passwords included. An unknown tool name ends the run in OpenAI Agents and Google. Wrong arguments go back to the model everywhere, but OpenAI Agents doesn't say which one was wrong.

## The table

One made-up tool, `get_order(order_id: int)`, and a fake model on my laptop that always makes the bad call I tell it to. Default settings everywhere.

^ What happens after one bad tool call. Python, 25 December 2026. The last column repeats the wrong argument until something stops it.
| Framework | Tool crashes | Unknown tool | Wrong argument | Broken JSON | Same mistake for ever |
|---|---|---|---|---|---|
| Anthropic SDK tool runner | goes on, **leaks the exception** | goes on, no tool names | goes on, names the argument | can't happen here | no limit unless you set one |
| Google Gen AI SDK | goes on, **leaks the exception** | **run dies**, `KeyError` | goes on, names the argument | can't happen here | stops after 10, empty answer |
| LangChain `create_agent`, LangGraph `ToolNode` | **run dies** | goes on, lists your tools | goes on, names the argument | **ends quietly, empty answer** | didn't stop in 30 |
| LiveKit Agents | goes on, generic text | goes on, lists your tools | goes on, names the argument | repairs it and **runs the tool** | after 4, asks for an answer without tools |
| MCP Python SDK server | generic text | no tool names | names the argument | can't happen here | up to the client |
| OpenAI Agents SDK | goes on, generic text | **run dies**, `ModelBehaviorError` | goes on, **doesn't say which** | goes on, generic text | dies after 10 turns |
| Pydantic AI | **run dies** | goes on, lists your tools | goes on, names the argument | goes on, says it's the JSON | **dies on the 2nd** |

Versions: anthropic 2.25.0, google-genai 3.12.0, langchain 1.7.1, langgraph 1.3.6 with langgraph-prebuilt 1.2.0, livekit-agents 1.9.7, mcp 2.4.1, openai-agents 0.30.0, pydantic-ai-slim 2.84.0.

"Can't happen here" means my test gives the arguments as an object, so there's no string to break. For MCP I looked at what the server returns. The client decides what the model gets.

[tool-error-text.py](/notes/tool-error-text.py) prints all of this for the versions you have, in a few seconds. One file, no API key, and it skips what you haven't installed.

## The exact text

The tool raised a `RuntimeError` with a made-up connection string in it. This is what went back to the model:

```text the tool crashed
Anthropic      RuntimeError('could not connect to postgresql://shop:hunter2@10.0.0.5:5432/orders (/srv/shop/db.py, line 88)')
Google         {"error": "Failed to invoke function get_order with converted arguments {'order_id': 17} from model returned
               function call argument {'order_id': 17} because of error could not connect to
               postgresql://shop:hunter2@10.0.0.5:5432/orders (/srv/shop/db.py, line 88)"}
LiveKit        An internal error occurred
MCP server     Error executing tool get_order
OpenAI Agents  An error occurred while running the tool.
```

(I wrapped the Google line, it's one line in reality.) LangChain, LangGraph and Pydantic AI aren't in there because the exception comes out of your `run()` or `invoke()` call instead.

A leak here is worse than one in a log. That text goes to the model provider, stays in the chat history, and the model can repeat it to the user.

Now the unknown tool. The model asked for `fetch_order`:

```text the model called a tool that doesn't exist
Anthropic      Error: Tool 'fetch_order' not found
LangChain      Error: fetch_order is not a valid tool, try one of [get_order].
LiveKit        Unknown function: fetch_order - available tools: get_order
MCP server     Unknown tool: fetch_order
Pydantic AI    {"error":"Unknown tool name: 'fetch_order'. Available tools: 'get_order'"}
```

And `order_id: "seventeen"`:

```text the model sent a string instead of a number
Anthropic      ValueError('Invalid arguments for function get_order: order_id: Input should be a valid integer, unable to parse string as an integer')
LangChain      Error invoking tool 'get_order' with kwargs {'order_id': 'seventeen'} with error:
                order_id: Input should be a valid integer, unable to parse string as an integer
                Please fix the error and try again.
OpenAI Agents  An error occurred while running the tool.
Pydantic AI    {"error":[{"type":"int_parsing","loc":["order_id"],"msg":"Input should be a valid integer, unable to parse string as an integer","input":"seventeen"}]}
```

With the OpenAI text, the model can't tell a typo from a dead database. A missing argument gives it the same sentence. Google, LiveKit and MCP name the argument too, and the script prints those.

I didn't ask a real model to recover from any of these. My check is simpler: is the information it would need in the text, yes or no?

## Four surprises

### LangChain can stop without an error

When the arguments were cut-off JSON, `{"order_id": 17`, the LangChain agent just finished. No exception, no tool result, empty answer. LangChain puts such a call in `invalid_tool_calls`, and [the loop only looks at `tool_calls`](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/factory.py#L2168-L2171). The model does hear about it if the user writes again. Until then, check for it yourself:

```python after agent.invoke()
last = result["messages"][-1]
if getattr(last, "invalid_tool_calls", None):
    ...   # the model tried to call a tool and nobody ran it
```

This is without streaming. With streaming it can go the other way and [run the tool on half the arguments](/notes/llm-stream-cut-off-no-error).

### LiveKit fixes the JSON and runs the tool

Same broken JSON, and my tool ran with 17. LiveKit [falls back to `json_repair`](https://github.com/livekit/agents/blob/livekit-agents%401.9.7/livekit-agents/livekit/agents/llm/utils.py#L618-L621) when the arguments don't parse, and logs a warning. Good for a missing bracket. Bad if the model was still writing `1742`. I measured how often [repaired JSON has wrong values](/notes/json-repair-truncated-output-wrong-values) in another note.

### Your broken data can look like the model's mistake

I let the tool validate a database row with Pydantic, and the row was bad. The model's call was perfect. LangChain and LangGraph told it this:

```text the arguments were fine, our row wasn't
Error invoking tool 'get_order' with kwargs {'order_id': 17} with error:
 total: Input should be a valid integer, unable to parse string as an integer
 Please fix the error and try again.
```

There's no `total` in the arguments, so there's nothing to fix. The tool runner from Anthropic says `Invalid arguments for function get_order`. Pydantic AI treats it as a retry and includes the bad value from the row, so here something does leak, although a normal exception doesn't. Google sends the value as well. LiveKit, MCP and OpenAI Agents stay generic.

### Pydantic AI allows one mistake per tool

The [default retry budget is 1](https://pydantic.dev/docs/ai/core-concepts/retries/), so the second wrong call in a row raises `ToolRetriesExceeded`. With `Agent(..., retries={"tools": 3})` it died on the fourth. At the other end, the Anthropic runner has [no limit by default](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/lib/tools/_beta_runner.py), so pass `max_iterations`. LangChain does have one: 9,999 steps in `create_agent`, 10,007 in plain LangGraph. I only read those two numbers in the source.

## The obvious fixes leak

The common advice is to catch the exception and hand its text to the model. These all kept the run alive, and they all sent my fake password along:

- `ToolNode(tools, handle_tool_errors=True)` in LangGraph.
- `failure_error_function=lambda ctx, e: str(e)` in OpenAI Agents. It doesn't even help with wrong arguments. The SDK [strips the detail](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/tool.py#L3014-L3031) before your function sees the error, so you get `Invalid JSON input for tool get_order`. The detail only comes back with `OPENAI_AGENTS_DONT_LOG_TOOL_DATA=0`, which also turns on logging of tool data.
- The middleware example in [LangChain's tools docs](https://docs.langchain.com/oss/python/langchain/tools), which ends in `content=f"Tool error: Please check your input and try again. ({e})"`. It also asks the model to check its input when your database is down.

LangChain's own [`ToolErrorMiddleware`](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/tool_error.py) has better advice in its docstring: name the exception type, not the message, since that "may carry sensitive or internal detail".

## One error format to copy

[Anthropic's docs](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls) say what a good tool error has: "what went wrong and what Claude should try next". I add two things, whether to retry and a reference for your log:

```json what the model gets
{"error": {"code": "order_not_found", "message": "There is no order 17.", "fix": "Ask the customer to read the number again.", "retry": "after_fix"}}
{"error": {"code": "internal", "message": "get_order failed on our side.", "fix": "Don't call it again with the same arguments. Tell the user it isn't working right now.", "retry": "no", "ref": "ba249ba9"}}
```

The rule behind it: you write every word the model reads. If you saw the failure coming, you raise `ToolProblem` with your own text. Everything else becomes the second line, and the real exception goes to your log under the same `ref`.

[safe_tool_errors.py](/notes/safe_tool_errors.py) is one file, standard library only:

```python one decorator
from safe_tool_errors import ToolProblem, safe_tool

@safe_tool(error=ToolError)
def get_order(order_id: int) -> str:
    """Look up one order."""
    order = db.find(order_id)
    if order is None:
        raise ToolProblem("order_not_found", f"There is no order {order_id}.",
                          "Ask the customer to read the number again.", retry="after_fix")
    return order.status
```

`error` is the exception your framework shows to the model as an error:

^ What to pass as error
| Framework | error= | Also needed |
|---|---|---|
| Anthropic | `anthropic.lib.tools.ToolError` | `max_iterations` |
| Google Gen AI | leave it out | catch the `KeyError` for unknown tools yourself |
| LangChain, LangGraph | `langchain_core.tools.ToolException` | `handle_tool_error=True` on the tool, or the run still dies |
| LiveKit | `livekit.agents.ToolError` | |
| MCP server | `mcp.server.mcpserver.exceptions.ToolError` | |
| OpenAI Agents | leave it out | the config below |
| Pydantic AI | `pydantic_ai.ToolFailed` | `retries={"tools": 3}` if one mistake is too few |

OpenAI Agents needs help with the two cases that never reach your function:

```python unknown tools and bad arguments in OpenAI Agents
from safe_tool_errors import openai_errors

config = RunConfig(tool_not_found_behavior="return_error_to_model",
                   tool_error_formatter=openai_errors(tools))
await Runner.run(agent, "...", run_config=config)
```

`tools` is your list of `function_tool` objects. Now `fetch_order` gets `Use one of: get_order.` and the wrong argument gets `Send a JSON object with: order_id (integer, required).`

Three things in the wrapper that are easy to get wrong if you write your own:

- **Don't swallow signals.** LangGraph's `interrupt()` works by raising an exception, so a plain `except Exception` in your tool eats the approval pause. Pydantic AI and LiveKit have signals like that too. The wrapper lets them through by name. If you have tools that wait for a person, read [the approval note](/notes/agent-tool-approval-unlisted-tools-run) as well.
- **Writes are different.** Use `safe_tool(writes=True)` for tools that change something. The text then says it may have gone through, because a timeout doesn't tell you. Retrying those is [its own problem](/notes/langgraph-retry-policy-default-errors-tool-runs-twice).
- **Raise outside the `except` block.** Otherwise the old exception travels along in `__context__`, and anything that prints the full traceback prints the password.

[The tests](/notes/safe-tool-errors-tests.py) run the wrapped tool in all eight setups against the same fake model and look for the password. I also broke the wrapper in nine ways, like letting it swallow the interrupt, and the tests went red each time.

## What this doesn't cover

- **`ToolProblem` with `str(e)` in it.** The wrapper can't stop you from doing that.
- **Generators, and normal functions that return a coroutine.** They fail after the wrapper is done, so the real exception gets out. Plain `def` and `async def` tools are fine.
- **Slow tools.** A tool that never answers isn't an exception. For MCP, see [who gives up first](/notes/mcp-tool-timeout).
- **Other versions and languages.** Python, one version each. These defaults move: LangGraph [stopped catching tool exceptions](https://github.com/langchain-ai/langgraph/issues/6486) on purpose in langgraph-prebuilt 1.0.2, so older tutorials tell you the opposite. Two of the generic answers above are new as well. OpenAI Agents [up to 0.22.3](https://github.com/openai/openai-agents-python/blob/v0.22.3/src/agents/tool.py#L1975) and the MCP Python SDK in version 1, [including 1.30.0](https://github.com/modelcontextprotocol/python-sdk/blob/v1.30.0/src/mcp/server/fastmcp/tools/base.py#L117), put the exception text in the message. I read that in their source and didn't run it. And there's [an open issue](https://github.com/modelcontextprotocol/python-sdk/issues/3659) saying the MCP server should answer an unknown tool with a protocol error, which is [what the spec says](https://modelcontextprotocol.io/specification/2026-07-28/server/tools).
- **The step before.** With strict schemas, a provider can stop wrong types from being generated at all. My fake model ignores schemas, so I can't tell you how often this happens for real.

## Quick answers

### Why does my LangGraph agent crash when a tool raises an exception?

Because the default only turns invalid arguments into a message for the model. Errors from inside the tool are [raised again](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode). `handle_tool_errors=True` keeps the run alive but sends the exception text to the model. Catching it in the tool and writing your own message avoids both.

### How do I fix "Tool not found in agent" in the OpenAI Agents SDK?

Set `tool_not_found_behavior="return_error_to_model"` in `RunConfig`. The [default raises `ModelBehaviorError`](https://openai.github.io/openai-agents-python/running_agents/). The built-in text is only `Tool 'x' not found.`, so add a `tool_error_formatter` if you want it to list the real names.

### Should a tool return the error or raise it?

Raise the framework's own tool error if it has one. Then the result can be marked as an error, which the Anthropic API has a field for (`is_error`). A returned string counts as a success, whatever it says. The [MCP docs](https://py.sdk.modelcontextprotocol.io/servers/handling-errors/) warn that it looks that way to the model too.

## Sources

- [LangGraph source, langgraph-prebuilt 1.2.0: ToolNode](https://github.com/langchain-ai/langgraph/blob/prebuilt%3D%3D1.2.0/libs/prebuilt/langgraph/prebuilt/tool_node.py#L405)
- [LangGraph issue 6486: tool errors no longer caught by default](https://github.com/langchain-ai/langgraph/issues/6486)
- [LangChain 1.7.1 source: ToolErrorMiddleware](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/tool_error.py)
- [LangChain docs: tools](https://docs.langchain.com/oss/python/langchain/tools)
- [OpenAI Agents SDK 0.30.0 source: default tool error text](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/tool.py#L2186-L2191)
- [OpenAI Agents SDK docs: running agents](https://openai.github.io/openai-agents-python/running_agents/)
- [Pydantic AI docs: retries](https://pydantic.dev/docs/ai/core-concepts/retries/)
- [Pydantic AI docs: tool execution, retries and failures](https://pydantic.dev/docs/ai/tools-toolsets/tools-advanced/)
- [LiveKit docs: tool definition and errors](https://docs.livekit.io/agents/logic/tools/definition/)
- [MCP Python SDK docs: handling errors](https://py.sdk.modelcontextprotocol.io/servers/handling-errors/)
- [MCP specification 2026-07-28: tools, error handling](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- [MCP Python SDK issue 3659: unknown tools](https://github.com/modelcontextprotocol/python-sdk/issues/3659)
- [Google Gen AI SDK 3.12.0 source: automatic function calling](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/_extra_utils.py#L418)
- [Anthropic SDK 2.25.0 source: how exceptions become tool results](https://github.com/anthropics/anthropic-sdk-python/blob/v2.25.0/src/anthropic/lib/tools/_tool_dispatch.py#L263)
- [Claude docs: handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
