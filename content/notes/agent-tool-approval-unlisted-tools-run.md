---
name: Tools nobody put on the approval list
kind: Experiment
short: Three agent SDKs, one fake shop server, and what happens to a tool you forgot to list, misspelled, or got from the MCP server a minute ago.
metaTitle: Human Approval for Agent Tools: What If One Isn't Listed?
metaDesc: I tested approval lists in LangChain, OpenAI Agents and Pydantic AI. Unlisted, misspelled and later-added tools ran. The fix, and a startup guard.
h1: Your agent's approval list, and the tools that aren't on it
published: 2026-12-26
updated: 2026-12-26
order: 40
group: Engineering
services: llm-application-development, ai-automation, architecture-review
related: mcp-tool-timeout, agent-tests-that-pass-without-testing, langgraph-retry-policy-default-errors-tool-runs-twice, agent-tool-raises-exception-crash-or-message, ai-agent-infinite-loop-default-step-limits, ai-agent-shows-wrong-customer-data, human-checks-every-ai-answer-time-saved-mistakes-missed, ai-agent-draft-emails-but-not-send-permissions, ai-agent-refund-limit-what-api-keys-can-restrict, undo-ai-agent-changes-crm-records-restore-window, nobody-approves-ai-agent-action-timeout-default, duplicate-tool-names-mcp-servers-which-one-runs
---

If you list the tools that need human approval, a tool that isn't on the list runs without asking. I tested LangChain, the OpenAI Agents SDK and Pydantic AI, and it was the same for a forgotten tool, a misspelled name and a tool the MCP server added later. No error, no warning. The fix is to turn the list around: name the tools that may run alone, and let everything else ask.

## What ran and what asked

I built a fake shop as an MCP server on my laptop, with `list_orders`, `refund_order` and `delete_order`. The model is fake too and always makes the call I tell it to. "Ran" means the server really executed the tool. "Asked" means the agent stopped for a person and the server never got that call.

^ langchain 1.7.1, openai-agents 0.30.0, pydantic-ai-slim 2.84.0, mcp 2.4.1. All tools are made up.
| Your setting | The model calls | LangChain | OpenAI Agents | Pydantic AI |
|---|---|---|---|---|
| Nothing | `refund_order` | ran | ran | ran |
| Ask for `refund_order` | `refund_order` | asked | asked | asked |
| Ask for `refund_order` | `delete_order` | **ran** | **ran** | **ran** |
| Ask for `refund_orders` | `refund_order` | **ran** | **ran** | **ran** |
| Ask for `Refund_Order` | `refund_order` | **ran** | **ran** | **ran** |
| Ask for `*` | `refund_order` | **ran** | **ran** | **ran** |
| Ask for `refund_order` | `delete_order`, added later | **ran** | **ran** | **ran** |
| Ask for everything | `delete_order` | asked | asked | asked |
| Only `list_orders` runs alone | `delete_order`, added later | asked | asked | asked |
| Only `list_orders` and `refund_orders` run alone | `refund_order` | asked | asked | asked |

Look at the last row. That's the same typo as in row four, but now it costs you one extra prompt.

The settings behind the columns:

- **LangChain:** `HumanInTheLoopMiddleware(interrupt_on={...})`. Both interrupt modes gave the same results.
- **OpenAI Agents:** `require_approval={...}` on a local MCP server.
- **Pydantic AI:** `toolset.approval_required(function)`. There's no list to fill in here. You write the function, and mine was `tool.name in names`, which is the obvious way to build a list. So those rows are about my function as much as the SDK.

This is how they're meant to work, and it's written down. OpenAI's docs say it best: ["Tools you leave out can run without approval, including tools the server adds later."](https://github.com/openai/openai-agents-python/blob/v0.30.0/docs/mcp.md) Someone [asked for the opposite default](https://github.com/openai/openai-agents-python/issues/6094) in November, and it was closed with "We're keeping the existing behavior for maps." People in that thread had already run the unlisted tool and the `*` on 0.25.0, with the same result. LangChain has it in [the docstring](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/human_in_the_loop.py#L508): "If a tool doesn't have an entry, it's auto-approved by default." In Pydantic AI, [leaving the function out](https://pydantic.dev/docs/ai/tools-toolsets/toolsets/) means every call asks.

## A typo in the tool name gets through

I also misspelled the other half, the part that says what to do with the tool:

^ Creating the object with one typo in it
| Typo | LangChain | OpenAI Agents |
|---|---|---|
| In the setting: `allowed_decisons`, `"alway"` | `ValueError` | `UserError` |
| In a decision: `["aprove"]` | accepted, and later it refuses your "approve" | no such setting |
| In the tool name: `refund_ordr` | accepted | accepted |

The name typo is fair enough, because at that moment neither of them can know the tool names. The LangChain middleware isn't given your tools when you create it, and the OpenAI server object isn't connected yet. Somebody has to compare the two lists later, and that's you.

## Turn the list around

One policy object, three SDKs. `Policy` comes from [tool_approval_guard.py](/notes/tool_approval_guard.py), one file, and `asks(name)` is true for everything that isn't in `run`. If a name is in both lists, it asks.

```python the same rule in each SDK
from tool_approval_guard import Policy

policy = Policy(ask=["refund_order", "delete_order"], run=["list_orders"])

# LangChain: build the map from every tool the agent gets, also the ones other middleware adds
every = [*tools, *(t for m in other_middleware for t in getattr(m, "tools", []))]
HumanInTheLoopMiddleware({t.name: policy.asks(t.name) for t in every})

# OpenAI Agents SDK
MCPServerStreamableHttp(params={"url": url},
                        require_approval=lambda ctx, agent, tool: policy.asks(tool.name))

# Pydantic AI
toolset.approval_required(lambda ctx, tool, args: policy.asks(tool.name))
```

Don't skip `other_middleware` in the LangChain one. `ShellToolMiddleware` brings its own `shell` tool, which isn't in the `tools` you pass. With a map made from `tools` only, my fake model's `echo` command ran without asking. With the line above, it asked.

For functions you write yourself, OpenAI Agents has `needs_approval=True` and Pydantic AI has `requires_approval=True` right on the tool. No name, so nothing to misspell. Both are off unless you set them. I ran both ways and got what you'd expect.

The price is more prompts, and I don't trust myself to read the fortieth one of the day. So do put the harmless tools in `run`. Just do it by name, after looking at them.

## Stop at startup when the lists don't match

Asking for unknown tools is the safety net. I'd still like to hear about a new tool before a customer's request finds it. So the guard compares your two lists with the live tool list and refuses to start:

```python before the agent takes traffic
policy.check(t.name for t in await server.list_tools())   # raises ApprovalListError
```

Or from CI, against a streamable HTTP server. With `refund_orders` misspelled and `delete_order` forgotten:

```text python tool_approval_guard.py --url http://127.0.0.1:8000/mcp --policy approvals.json
STOP
live tool 'delete_order' has no decision
live tool 'refund_order' has no decision
'refund_orders' is listed but isn't a live tool, did you mean 'refund_order'?
```

`approvals.json` is `{"ask": [...], "run": [...]}`. It exits with 0 when the lists match, 1 when they don't, and 2 when it couldn't check. It reads all pages of the list and never calls a tool. The CLI doesn't send auth headers, so for a server with a login use `policy.check()` inside your app.

[The tests](/notes/tool-approval-guard-tests.py) run it against a real MCP server on 127.0.0.1 that gains a tool between two checks. I also broke the guard in seven ways, like reading only the first page, and the tests went red each time.

## Tools that show up later

MCP servers may change their tool list, and there's [a notification for it](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), which clients have to subscribe to in the current spec. When your agent sees the new tool depends on the client:

- **OpenAI Agents** asks for the list again on every turn. In my run, `list_orders` made the server add `delete_order`, and the next step of the same run could call it. With `cache_tools_list=True` the new tool wasn't there, and calling it ended in "Tool delete_order not found".
- **LangChain** keeps the tools you gave `create_agent`. The late call came back as "not a valid tool". It ran once I built the agent again from a fresh list, which is what the table shows.
- **Pydantic AI's** own MCP client [caches the list](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/pydantic_ai_slim/pydantic_ai/mcp.py#L1025) until the server says it changed or the connection closes. The same comment warns that on the 2026-07-28 protocol, a change between requests doesn't clear the cache. I read that part. My test uses a small client that lists before every step.

A startup check can't see any of this, so keep the turned-around rule in the agent and run the check again on a schedule.

## Which name goes on the list?

Prefixes make this worse, because the model may see a different name than the server uses.

- **OpenAI Agents** with `include_server_in_tool_names`: the model saw `mcp_shop__refund_order`, but the policy wants the plain `refund_order`. With the long name on the list, the refund ran.
- **Pydantic AI** depends on the order. `.approval_required(f).prefixed("shop")` gives your function the plain name. `.prefixed("shop").approval_required(f)` gives it `shop_refund_order`, and my check for the plain name let the refund through.
- **LangChain** compares with the name in the model's tool call.

With a `run` list, getting this wrong only means it asks too often.

## The same setting can mean the opposite

I didn't run these. It's from docs and source, checked on 25 December 2026.

^ What happens to a tool you didn't mention, elsewhere
| Where | Tool without its own entry |
|---|---|
| Claude Managed Agents, MCP toolsets | [Asks by default](https://platform.claude.com/docs/en/managed-agents/permission-policies), and a default you set covers tools the server adds later. Built-in and custom tools default to running. On Amazon Bedrock the defaults differ |
| LiteLLM 1.115.0, MCP gateway | Only runs tools by itself [if every MCP entry says "never"](https://github.com/BerriAI/litellm/blob/v1.115.0/litellm/responses/mcp/litellm_proxy_mcp_handler.py#L779). Otherwise the calls come back to you |
| OpenAI API, hosted MCP tool | [Asks by default](https://developers.openai.com/api/docs/guides/tools-connectors-mcp). A `never` list is for "just the tools you'd like to skip approvals for" |
| Vercel AI SDK 7.1.20 | [Runs](https://github.com/vercel/ai/blob/ai%407.1.20/packages/ai/src/generate-text/resolve-tool-approval.ts#L93), unless the tool itself has `needsApproval`. The map is typed by your tool names, so TypeScript can catch a typo when it knows them |

The OpenAI one can bite you. `{"never": {"tool_names": ["list_orders"]}}` on the hosted tool reads as "ask for the rest". I gave the same object to a local MCP server in the Agents SDK, and `delete_order` ran.

## What this doesn't cover

- **Same name, new behavior.** The guard compares names. If `list_orders` starts deleting things, it passes. LiteLLM can pin tool definitions, and [this open issue](https://github.com/BerriAI/litellm/issues/44093) is about what such a pin should include.
- **The official MCP clients of LangChain and Pydantic AI.** They need a package I didn't have, so I used small bridges on top of the MCP Python SDK. The approval code is the real one.
- **Other versions.** One version each, in Python. Run [approval-gap-test.py](/notes/approval-gap-test.py) on yours. It prints the table with your versions, in about ten seconds.
- **Approval isn't access control.** If the agent should never delete orders, don't give it a token that can.

## Quick answers

### Does "*" work as a wildcard in an approval list?

Not in LangChain's `interrupt_on` or in `require_approval` in the OpenAI Agents SDK. Both look up the exact name, so `*` only matches a tool called `*`. Use `"always"` in OpenAI Agents, or build the LangChain map from your live tools.

### How do I require approval for all MCP tools, including new ones?

In the OpenAI Agents SDK, set `require_approval="always"`. In Pydantic AI, call `.approval_required()` without a function. In LangChain, set every name from your current tool list to `True` each time you build the agent, including tools that other middleware adds. In my test, a tool the server had only just added then asked in all three.

## Sources

- [OpenAI Agents SDK 0.30.0 docs: MCP approval policies](https://github.com/openai/openai-agents-python/blob/v0.30.0/docs/mcp.md)
- [OpenAI Agents SDK issue 6094: tools absent from the map](https://github.com/openai/openai-agents-python/issues/6094)
- [LangChain 1.7.1 source: human-in-the-loop middleware](https://github.com/langchain-ai/langchain/blob/langchain%3D%3D1.7.1/libs/langchain_v1/langchain/agents/middleware/human_in_the_loop.py)
- [Pydantic AI docs: toolsets and approval](https://pydantic.dev/docs/ai/tools-toolsets/toolsets/)
- [Pydantic AI 2.84.0 source: MCP tool list cache](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/pydantic_ai_slim/pydantic_ai/mcp.py#L1025)
- [MCP specification 2026-07-28: tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- [OpenAI API docs: MCP servers](https://developers.openai.com/api/docs/guides/tools-connectors-mcp)
- [Claude Managed Agents: permission policies](https://platform.claude.com/docs/en/managed-agents/permission-policies)
- [LiteLLM 1.115.0 source: when MCP tools run by themselves](https://github.com/BerriAI/litellm/blob/v1.115.0/litellm/responses/mcp/litellm_proxy_mcp_handler.py#L779)
- [LiteLLM issue 44093: what a tool pin includes](https://github.com/BerriAI/litellm/issues/44093)
- [Vercel AI SDK 7.1.20 source: how approval is resolved](https://github.com/vercel/ai/blob/ai%407.1.20/packages/ai/src/generate-text/resolve-tool-approval.ts#L93)
