---
name: Two tools, one name
kind: Experiment
short: I gave two tools the same name in every agent framework I had. Some refuse, some keep the last one, one server keeps the first. In three setups the model read one description and the other function ran.
metaTitle: Duplicate Tool Names in MCP and Agents: Which One Runs?
metaDesc: Two MCP servers or agent tools with the same name. Which one runs in LangChain, OpenAI Agents, Pydantic AI, MCP and more, tested, plus a startup check.
h1: Two tools have the same name. Which one runs?
published: 2026-12-26
updated: 2026-12-26
order: 98
group: Engineering
services: llm-application-development
related: agent-tool-approval-unlisted-tools-run, tool-docstring-args-description-sent-to-model-by-framework, agent-tool-raises-exception-crash-or-message
---

Usually the last one you registered, and often nobody tells you. LangChain, LangGraph, the Anthropic tool runner and google-genai functions ran the second tool in silence. OpenAI Agents does it with a warning, but refuses two MCP servers that clash. Pydantic AI and LiveKit raise an error. An MCP Python server keeps the first or the last, depending on how you add them. Put your own prefix on every server's tools, and stop at startup if two names still match.

## The same two tools everywhere

Both are called `update_order`. One says "Show what would change in an order. Saves nothing." The other says "Save the changes to an order." A dummy model on my laptop always calls `update_order`. I ran every row twice with the tools swapped. The tools and servers are made up.

^ Two tools called update_order. Versions as installed, run on 26 December 2026
| Setup | Descriptions the model gets | What runs | What you're told |
|---|---|---|---|
| Anthropic SDK 2.25.0, `tool_runner` | both | second | nothing |
| google-genai 3.12.0, two functions | both | second | nothing |
| google-genai, one of them from an MCP server | none | nothing | `ValueError` |
| LangChain 1.7.1, `create_agent` | second | second | nothing |
| LangGraph, `bind_tools` + `ToolNode` (prebuilt 1.2.0) | both | second | nothing |
| LiteLLM 1.115.0, `completion` | both | your loop decides | nothing |
| LiveKit Agents, Python 1.9.7 and Node 1.12.1 | none | nothing | error |
| MCP Python SDK 2.4.1, server with `@tool()` twice | **first** | **first** | warning |
| MCP Python SDK, `MCPServer(tools=[...])` | second | second | warning |
| MCP Python SDK, `ClientSessionGroup` with two servers | none | nothing | `MCPError` |
| OpenAI Agents 0.30.0, two functions | second | second | warning |
| OpenAI Agents, your function + an MCP server | your function | your function | warning |
| OpenAI Agents, two MCP servers | none | nothing | `UserError` |
| OpenAI Node 6.49.0, `runTools` | both | second | nothing |
| OpenAI 3.76.1 and Anthropic 2.25.0 for Python, plain request | both | your loop decides | nothing |
| Pydantic AI 2.84.0, one list or two toolsets | none | nothing | `UserError` |

"Nothing" means nothing about the clash. google-genai does log a general warning about automatic function calling.

Swapping the order swapped the winner in every row with a "first" or "second". So the order of a list decides whether your agent previews or saves.

"Both" is worse than it looks. A call to a function tool brings back a name and arguments, not which description they came from. Even if the model reads the two descriptions and picks the right one, it has no way to say which one it meant.

The OpenAI Agents warning doesn't name the tool by default: "Tool name collision detected." Set `OPENAI_AGENTS_DONT_LOG_TOOL_DATA=0` to see which one.

These I only read, because they aren't on my disk or don't start without extra packages:

^ Read in source or docs on 26 December 2026, not run
| Setup | What it says |
|---|---|
| FastMCP 4.2.11 (standalone) | Same server twice: [warns, the new one wins](https://github.com/PrefectHQ/fastmcp/blob/v4.2.11/docs/servers/tools.mdx). Two mounted servers without a namespace: [the first one wins](https://github.com/PrefectHQ/fastmcp/blob/v4.2.11/docs/servers/composition.mdx), unless one tool has a higher version |
| langchain-mcp-adapters 0.3.2 | [Hands you both](https://github.com/langchain-ai/langchain-mcp-adapters/blob/langchain-mcp-adapters==0.3.2/langchain_mcp_adapters/client.py#L213), in the order of your config. `create_agent` then keeps the last |
| LiteLLM 1.115.0, MCP gateway | [Puts the server's name in front](https://github.com/BerriAI/litellm/blob/v1.115.0/litellm/proxy/mcp_server/catalog.py#L983) when it lists tools, so there's no clash |
| MCP TypeScript SDK 1.32.3 and 2.6.0, server | [Throws](https://github.com/modelcontextprotocol/typescript-sdk/blob/1.32.3/src/server/mcp.ts#L1133) `Tool update_order is already registered` |
| Vercel AI SDK 7.1.20 | Tools are an object, so `{...one, ...two}` keeps the last. [Their example says so](https://github.com/vercel/ai/blob/ai%407.1.20/content/cookbook/01-next/73-mcp-tools.mdx) in a comment |

## When the model reads one and the other one runs

I went looking for this on purpose, and it's real. The short version from LangChain:

```python the model is only offered the preview
tools = [preview_tool, save_tool]        # both are named "update_order"

@wrap_model_call
def only_the_preview(request, handler):
    return handler(request.override(tools=[tools[0]]))

create_agent(model, tools=tools, middleware=[only_the_preview])
```

```text python duplicate_tool_table.py picks
LangChain create_agent, middleware picks  (langchain 1.7.1, functions)
  preview then save  model sees: preview          ran: save     (second) silent  <-- the model saw the other one
```

The model got one tool, described as "Saves nothing". The one that saves ran. No error, no log line.

Choosing tools in middleware is [a documented pattern](https://docs.langchain.com/oss/python/langchain/middleware/custom), and "permission control" is one of the listed reasons. Registering all of them upfront is part of it. The check in between only asks if the name exists. If you filter `request.tools` instead of your own list, you don't get this mix-up, but the first tool is already gone from it.

I got the same mismatch in two more setups, with one MCP server that lists a name twice and runs its first match. I wrote that server myself, as a stand-in for a careless proxy. `ClientSessionGroup` (silent) and OpenAI Agents (warning) both kept the second description, and the server ran the first tool. The Anthropic runner sent both. google-genai refused.

People have hit this outside a test, too. In November 2025 a Cursor user reported that calls to `mcp_servertwo_mytool` [went to server one](https://forum.cursor.com/t/critical-bug-cursor-routing-tool-calls-to-wrong-mcp-servers/141782). In [a similar thread](https://forum.cursor.com/t/mcp-tool-routing-ignores-server-name-when-multiple-servers-expose-same-tool-name/148059) from January 2026, the reporter said 2.3 fixed it, and another user wasn't sure. So a prefix only helps if the client also uses it to route.

## Where each one decides

^ File and line in the installed versions
| Package | Where | What it does |
|---|---|---|
| anthropic | `lib/tools/_tool_dispatch.py` 174 | dict by name, the later one replaces |
| google-genai | `_extra_utils.py` 195, 202, 688 | functions replace, MCP tools raise |
| langchain | `agents/factory.py` 1176, 1409 | sends what's left in `ToolNode`; the middleware check compares names only |
| langgraph-prebuilt | `tool_node.py` 826 | dict by name, the later one replaces |
| livekit-agents | `llm/tool_context.py` 667 | raises, unless it's the same object |
| mcp, server | `server/mcpserver/tools/tool_manager.py` 27 and 61 to 65 | the constructor overwrites, `add_tool` returns the old one |
| mcp, client | `client/session_group.py` 444 | compares with earlier servers only, so a repeat inside one server gets through |
| openai (Node) | `src/lib/AbstractChatCompletionRunner.ts` 378 | object by name, the later one replaces |
| openai-agents | `_tool_identity.py` 562 to 584, `mcp/util.py` 566, `agent.py` 340 | keeps the last; raises across servers; MCP tools go before your functions, so yours win |
| pydantic-ai | `toolsets/function.py` 825, `toolsets/combined.py` 77 to 81 | raises |

## What the spec and the APIs say

The [MCP specification, version 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), says names "SHOULD be unique within a server". Across servers it promises nothing: clients that combine servers "SHOULD implement a disambiguation strategy such as prefixing tool names with a server identifier".

It also says the name a server reports about itself "SHOULD NOT be relied upon" for that. The example in the docstring of `ClientSessionGroup` does exactly this. I started two servers that both call themselves `shop`, used that hook, and got `already exist in group tools`. Use a label you chose.

^ What the model APIs document about tool names. I read this and sent nothing to a real API
| API | Allowed | Unique? |
|---|---|---|
| Anthropic | [1 to 128 of a-z, A-Z, 0-9, _ and -](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools) | The docs say to [check for duplicate names](https://platform.claude.com/docs/en/agents-and-tools/tool-use/troubleshooting-tool-use). Users have posted a 400: ["Tool names must be unique"](https://github.com/anthropics/claude-code/issues/10697) |
| Google Gemini | [up to 128, also dots and colons](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/types.py#L5275) | ["Unique function name"](https://ai.google.dev/gemini-api/docs/function-calling) |
| OpenAI | [up to 64 of a-z, A-Z, 0-9, _ and -](https://github.com/openai/openai-python/blob/v3.76.1/src/openai/types/shared_params/function_definition.py), for chat completions | I found no rule in the function calling or MCP guide |

So with Claude, a "both" row probably ends in a 400 before anything runs. My dummy accepts everything.

## The issues, as of 26 December 2026

- [LangGraph 7988](https://github.com/langchain-ai/langgraph/issues/7988), silent overwrite in `ToolNode`: open since June, 12 comments. Two pull requests that raise an error ([7995](https://github.com/langchain-ai/langgraph/pull/7995), [9065](https://github.com/langchain-ai/langgraph/pull/9065)) were closed by a bot within a minute, because the authors weren't assigned to the issue.
- [langchain-mcp-adapters 605](https://github.com/langchain-ai/langchain-mcp-adapters/issues/605): closed in August, pointing to `tool_name_prefix=True`. In 0.3.2 it's still off by default.
- [OpenAI Agents 1167](https://github.com/openai/openai-agents-python/issues/1167), a hang with duplicate names: closed in May. 0.30.0 raises a clear error.
- [OpenAI forum](https://community.openai.com/t/how-response-api-dealing-with-two-mcp-with-different-server-label-but-the-same-tool-name/1366997), two hosted MCP servers: one user saw only the first server's tool being called. Nobody confirmed how it's meant to work.

## The fix: your prefix, then a check

^ The setting in each one. "Ran" means both tools could be called and the right one ran
| Setup | Setting |
|---|---|
| Anthropic SDK | None that I found. Wrap each MCP tool with `beta_async_tool(call, name=f"{label}_{t.name}", ...)` (ran) |
| FastMCP | `mount(server, namespace="shop")`, and `on_duplicate="error"` (read) |
| google-genai | None that I found. It raises for MCP, so rename your functions |
| LangChain | `MultiServerMCPClient(..., tool_name_prefix=True)` (read). Nothing for your own functions |
| LiteLLM gateway | On by default (read) |
| MCP `ClientSessionGroup` | `component_name_hook`, with your own label (ran) |
| OpenAI Agents | `mcp_config={"include_server_in_tool_names": True}` (ran), plus `RunConfig(tool_name_collision_policy="error")` (ran) |
| Pydantic AI | `toolset.prefixed("shop")` (ran) |

A prefix changes the name your approval rules have to match. [That can switch an approval off](/notes/agent-tool-approval-unlisted-tools-run), so test them again.

### Names get long

I gave each one a 40-character server label and a 40-character tool name, 81 with the underscore. Then a tool called `admin.orders.list`, which is fine in MCP but outside what OpenAI and Anthropic document.

^ The name that was really sent
| Setup | 40 + 40 characters | admin.orders.list |
|---|---|---|
| OpenAI Agents, server names on | cut to 64: `mcp_analytics_warehouse_production_eu_west_1__export_cu_53715ac7` | `mcp_shop__admin_orders_list` |
| Pydantic AI, `.prefixed()` | all 81 | `shop_admin.orders.list` |
| LiteLLM to Anthropic, name set by hand | all 81 | `admin_orders_list` |
| Anthropic, google-genai, LangChain, LiteLLM to OpenAI, OpenAI Agents and Pydantic AI, name set by hand | all 81 | unchanged |

LangChain, OpenAI Agents and Pydantic AI were talking to an OpenAI-style API here.

Two of these repair names. OpenAI Agents cuts at 64, and the model loses most of the tool's name for it. LiteLLM [fixes names for Anthropic](https://github.com/BerriAI/litellm/blob/v1.115.0/litellm/llms/anthropic/chat/transformation.py#L186): the dots become underscores, anything over 128 is cut, and your code still gets the original name back. The others leave it to the API to complain. Claude Code [leaves out any tool over 128](https://code.claude.com/docs/en/errors#mcp-tool-name-over-128-characters). Short labels are the easy way out: `crm`, not `analytics_warehouse_production`.

### Refuse to start

[tool_name_check.py](/notes/tool_name_check.py) is one file. Give it saved `tools/list` replies, or your MCP config. With made-up lists:

```text python tool_name_check.py shop.json crm.json shop_eu.json
8 tools from 3 servers, names as {tool}
  SAME      update_order  <- shop: update_order, crm: update_order
  ALMOST    getOrder, get_order  <- shop: getOrder, crm: get_order
  BAD CHARS reports.daily  <- crm: reports.daily
If you add the prefix {server}_{tool}:
  SAME      shop_eu_refund  <- shop: eu_refund, shop_eu: refund
  BAD CHARS crm_reports.daily  <- crm: reports.daily
  TOO LONG  shop_eu_export_orders_with_line_items_refunds_and_shipping_labels (65 characters, limit 64)  <- shop_eu: export_orders_with_line_items_refunds_and_shipping_labels
STOP
```

Look at `shop_eu_refund`. With a single underscore, `shop` + `eu_refund` and `shop_eu` + `refund` become the same name. The prefix made a new clash. A double underscore, or labels without underscores, avoids this one.

`--config mcp.json` asks your real servers. It starts them with the commands in that file, like your client would, and only requests the list. In your own code:

```python before the agent takes traffic
from tool_name_check import check

check({"agent": [t.name for t in tools]})   # raises ToolNameError
```

Pass the list you give the framework. Afterwards is too late, because the loser is already gone. "Almost" is only a warning: `getOrder` and `get_order` are two valid names, just easy to mix up. [The tests](/notes/tool-name-check-tests.py) use real local servers. I broke the checker in 39 ways, and after I'd added the missing checks they caught all of them.

## A server you don't control

A third-party server can add a tool in its next update, and that name can be one of yours. Mostly that's an accident, since everybody likes `search`. It could also be on purpose. The defence is the same: a prefix you picked, allow only the tools you want, and run the check again whenever the list changes. A startup check doesn't see a tool that shows up at noon.

## What I didn't check

- No real model and no real API. How often a model picks badly between two descriptions isn't in here.
- One version of each package. Run [duplicate_tool_table.py](/notes/duplicate_tool_table.py) and [duplicate-tool-table.mjs](/notes/duplicate-tool-table.mjs) on yours. The name lengths come from [tool_name_length.py](/notes/tool_name_length.py).
- LiveKit and Pydantic AI with real MCP servers need packages I didn't have.
- All rows, including the error texts, are in [duplicate-tool-names-results.csv](/notes/duplicate-tool-names-results.csv).

## Quick answers

### Can two MCP servers have a tool with the same name?

Yes. The spec only asks for unique names inside one server. Your client has to keep them apart, normally with a prefix. OpenAI Agents, google-genai and the MCP SDK's `ClientSessionGroup` stop with an error if you don't. LangChain keeps the last one without a word.

### Does LangChain warn about duplicate tool names?

No, not in `create_agent` 1.7.1 or `ToolNode` from langgraph-prebuilt 1.2.0. The later tool replaces the earlier one. Check the names yourself before you build the agent.

## Sources

- [MCP specification 2026-07-28: tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- [LangGraph issue 7988: ToolNode overwrites duplicate names](https://github.com/langchain-ai/langgraph/issues/7988)
- [langchain-mcp-adapters issue 605](https://github.com/langchain-ai/langchain-mcp-adapters/issues/605)
- [langchain-mcp-adapters 0.3.2 source: tool name prefix](https://github.com/langchain-ai/langchain-mcp-adapters/blob/langchain-mcp-adapters==0.3.2/langchain_mcp_adapters/tools.py)
- [LangChain docs: selecting tools in middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom)
- [OpenAI Agents SDK issue 1167](https://github.com/openai/openai-agents-python/issues/1167)
- [OpenAI Agents SDK 0.30.0 docs: MCP](https://github.com/openai/openai-agents-python/blob/v0.30.0/docs/mcp.md)
- [Pydantic AI docs: toolsets](https://pydantic.dev/docs/ai/tools-toolsets/toolsets/)
- [Claude docs: define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)
- [Claude docs: troubleshooting tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/troubleshooting-tool-use)
- [Gemini API docs: function calling](https://ai.google.dev/gemini-api/docs/function-calling)
- [Claude Code docs: MCP tool name over 128 characters](https://code.claude.com/docs/en/errors#mcp-tool-name-over-128-characters)
