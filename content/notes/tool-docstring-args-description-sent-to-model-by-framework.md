---
name: Does the model see your Args section?
kind: Experiment
short: One tool, twelve ways to document it, eleven setups. I read the schema out of the real request to see where the parameter text lands, and which lines never get sent.
metaTitle: Does the LLM See Your Tool Docstring's Args Section?
metaDesc: Where the Args text of a tool docstring lands in LangChain, MCP, OpenAI Agents, Pydantic AI and more, and which lines never reach the model. Tested.
h1: Does the model see the Args section of your tool's docstring?
published: 2026-12-26
updated: 2026-12-26
order: 78
group: Engineering
services: llm-application-development
related: agent-tool-return-value-python-repr-instead-of-json, pydantic-field-constraints-structured-output-by-sdk, mcp-input-should-be-a-valid-list-json-string, agent-tool-returns-image-base64-text-or-omitted-by-framework, duplicate-tool-names-mcp-servers-which-one-runs
---

Yes, in all 11 setups I tested, if it's a clean Google-style docstring. What changes is where it lands. OpenAI Agents, Pydantic AI, LiveKit and Anthropic's helper put each line on its parameter. MCP, google-genai and LangChain's `@tool` leave it inside the tool description. The text you should worry about is whatever comes after `Args`: in 5 of the 11 setups, a rule written down there never reached the model.

## Where the Args text lands

I gave every framework the same made-up tool, `search_orders(query, limit)`, and let it send a real request to a dummy LLM server on my laptop. Then I read the tool schema out of that request. For MCP I read the server's `tools/list` reply.

"Parameter" means the text is in that parameter's `description`. "Tool text" means it's still in the request, inside the description of the whole tool.

^ Where the parameter descriptions end up, by docstring style. Python 3.12, default settings, captured on 25 December 2026.
| Setup | Google | NumPy | Sphinx | Google, no empty line above Args | Markdown bullets |
|---|---|---|---|---|---|
| Anthropic SDK 2.25.0, `beta_tool` | parameter | parameter | parameter | parameter | tool text |
| google-genai 3.12.0, plain function | tool text | tool text | tool text | tool text | tool text |
| instructor 1.18.0, docstring on the class | both | both | both | both | tool text |
| LangChain, `@tool` | tool text | tool text | tool text | tool text | tool text |
| LangChain, `@tool(parse_docstring=True)` | parameter | **raises** | **raises** | **raises** | **raises** |
| LangChain, plain function to `bind_tools` | parameter | tool text | tool text | tool text | tool text |
| LangChain, plain function to `create_agent` | tool text | tool text | tool text | tool text | tool text |
| LiveKit Agents 1.9.7, `function_tool` | parameter | parameter | parameter | parameter | tool text |
| MCP Python SDK 2.4.1, server | tool text | tool text | tool text | tool text | tool text |
| OpenAI Agents 0.30.0, `function_tool` | parameter | parameter | parameter | parameter | tool text |
| Pydantic AI 2.84.0 | parameter | parameter | parameter | tool text | tool text |

LangChain here is langchain-core 1.9.6 and langchain 1.7.1. instructor takes a class instead of a function, so I put the same docstring on a class.

LangChain gives you two answers for the same plain function. `bind_tools` parses the docstring. `create_agent` wraps the function with `@tool` first, and `@tool` doesn't parse.

The bullets are plain Markdown: `Parameters:` and then `- query: ...`. Nothing parsed them.

"Tool text" isn't a bug by itself. The model still gets the words. google-genai does it on purpose, and [the comment in its source](https://github.com/googleapis/python-genai/blob/main/google/genai/types.py) says Google-style docstrings are "closest to what the model is trained on".

## The lines that never get sent

Now the part that can hurt. I put one rule at the very end of the docstring:

```python a rule in the wrong place
def search_orders(query: str, limit: int = 10) -> str:
    """Search orders.

    Args:
        query: Customer name or order id like AC-1042.
        limit: Most rows to return, 1 to 50.

    Returns:
        Matching orders, newest first.

    Raises:
        ValueError: The id is malformed.

    Never use this for refunds.
    """
```

This is the whole description OpenAI Agents sent for it:

```json openai-agents 0.30.0, the description field
"description": "Search orders."
```

Both parameters had their text. The refund rule was nowhere in the request. No error, no warning in the logs.

^ What happens to a rule placed after the Args section, and to three other habits
| Setup | Rule after Args | Name typo in Args | `Annotated[str, "text"]` | Docstring and Field disagree |
|---|---|---|---|---|
| Anthropic SDK | **gone** | that text is gone | **gone** | Field wins |
| google-genai | sent | stays in tool text | **gone** | Field wins, docstring also sent |
| instructor | sent | stays in tool text | **gone** | Field wins, docstring also sent |
| LangChain, `@tool` | sent | stays in tool text | parameter | Field wins, docstring also sent |
| LangChain, `parse_docstring=True` | **gone** | raises | raises | docstring wins |
| LangChain, plain to `bind_tools` | **gone** | raises | parameter | docstring wins |
| LangChain, plain to `create_agent` | sent | stays in tool text | parameter | Field wins, docstring also sent |
| LiveKit Agents | **gone** | that text is gone | **gone** | Field wins |
| MCP server | sent | stays in tool text | **gone** | Field wins, docstring also sent |
| OpenAI Agents | **gone** | that text is gone | parameter | docstring wins |
| Pydantic AI | sent | that text is gone | **gone** | Field wins |

Reading it column by column:

- **Rule after Args.** I also tried it straight after `Args`, after `Returns`, and as a `Note:` block below `Args`. The same five lost it each time. The same five drop the `Returns` text too. OpenAI Agents is stricter still: a `Note:` block *above* `Args` was gone as well, along with the plain sentence I wrote after it.
- **Name typo.** The function says `limit`, the docstring says `max_rows`. In four setups the description silently disappears. LangChain's two parsing routes stop with `Arg max_rows in docstring not found in function signature`, which I'd rather have.
- **`Annotated[str, "text"]`.** A bare string works in OpenAI Agents and most LangChain routes. In six other setups it's just metadata that nothing reads.
- **Both.** "Docstring also sent" means the model gets two different texts for one parameter: the new one on the parameter, the stale one in the tool description.

One more that isn't in the table: an empty line between two parameters inside `Args`. LangChain's two parsing routes stop reading there. `query` kept its text, `limit` lost it, and nothing raised. The other nine setups still sent both.

## What duplicates cost

If you add `Field` descriptions and leave the `Args` section in, five setups send the text twice: google-genai, instructor, LangChain's `@tool`, `create_agent` and MCP. instructor does it even without `Field`.

For my two short parameters that was 103 to 115 extra characters, or 34 to 35 tokens (tiktoken's `o200k_base` on the compact JSON). The MCP tool went from 106 tokens to 141. Providers reformat tools on their side, so take it as an estimate. You send it again with every request that offers the tool.

## The version that worked nearly everywhere

Rules at the top, parameter text in `Field`, no `Args` section:

```python one tool that survives the move
from typing import Annotated
from pydantic import Field

def search_orders(
    query: Annotated[str, Field(description="Customer name or order id like AC-1042.")],
    limit: Annotated[int, Field(description="Most rows to return, 1 to 50.")] = 10,
) -> str:
    """Search orders.

    Never use this for refunds.
    """
```

In 10 of 11 setups the rule arrived and both descriptions sat on their parameters. The exception is `@tool(parse_docstring=True)`, which raises `Found invalid Google-Style docstring` because there's no `Args` section. Drop the flag or add `error_on_invalid_docstring=False`.

If you'd rather keep your docstrings:

^ The setting that changes it. I ran the ones marked ran, the rest is from the source.
| Setup | What to change |
|---|---|
| Anthropic SDK | `beta_tool(fn, description="...")` keeps your rules, parameters still come from the docstring (ran) |
| google-genai | No switch that I found. Use `Field` (ran) |
| instructor | No switch that I found. Drop `Args` from the class and use `Field` (ran) |
| LangChain | `@tool(parse_docstring=True)`, Google style only (ran) |
| LiveKit Agents | `function_tool(fn, description="...")` (ran) |
| MCP server | No switch. Use `Field` (ran) |
| OpenAI Agents | `description_override="..."` (ran), `docstring_style="numpy"` if it guesses wrong |
| Pydantic AI | `require_parameter_descriptions=True` turns a typo into an error (ran), `docstring_format="numpy"` if it guesses wrong |

Two of those bite. Pydantic AI's `require_parameter_descriptions` only looks at the docstring, so it also rejected a tool where every parameter had a `Field` description. And `use_docstring_info=False` in OpenAI Agents left me with an empty tool description.

LangChain's `error_on_invalid_docstring=False` stops the "invalid docstring" error, but a wrong parameter name still raises.

## Why each one does it

Line numbers are for the versions above, plus langgraph-prebuilt 1.2.0.

^ Where the decision is made
| Package | File and line | What it does |
|---|---|---|
| anthropic | `lib/tools/_beta_functions.py` 216 to 223, 255 to 261 | description is the short plus long text from `docstring_parser`; fills a parameter only if it has no description yet |
| google-genai | `_automatic_function_calling_util.py` 392 | whole docstring becomes the description |
| instructor | `v2/providers/openai/schema.py` 46 to 54 | copies text to the fields, leaves the class docstring as it is |
| langchain-core | `tools/structured.py` 268 to 269 | without `parse_docstring`, uses the raw docstring |
| langchain-core | `utils/function_calling.py` 235 and 772 to 774 | plain functions get `parse_docstring=True`; the parser stops at `Args:` |
| langchain-core | `tools/base.py` 166 to 168, 198 | raises on an unknown name; docstring text beats the annotation |
| langgraph | `prebuilt/tool_node.py` 823 | `create_agent` turns a plain function into a `@tool` here |
| livekit-agents | `llm/tool_context.py` 440, `llm/utils.py` 565 to 566 | same parser as Anthropic, docstring only fills gaps |
| mcp | `server/mcpserver/tools/base.py` 100 | `description or fn.__doc__`, no parsing at all |
| openai-agents | `function_schema.py` 275 to 276, 449, 569 | takes the first text section only; docstring beats the annotation |
| pydantic-ai | `_griffe.py` 93 to 103, `_function_schema.py` 1136 | joins all text and note sections; docstring only fills gaps |

Keeping only the first text section is how OpenAI Agents loses the `Note:`. The parser cuts the docstring into sections, and a `Note:` or anything after `Args` is a new one.

## Is it going to change?

State on 25 December 2026:

- [MCP python-sdk #226](https://github.com/modelcontextprotocol/python-sdk/issues/226) asks for parsing: open since February 2025, labelled "needs decision". Three pull requests ([1979](https://github.com/modelcontextprotocol/python-sdk/pull/1979), [2295](https://github.com/modelcontextprotocol/python-sdk/pull/2295), [2876](https://github.com/modelcontextprotocol/python-sdk/pull/2876)) were closed without merging. A maintainer said in February 2026 that Pydantic will move its parser into a separate package so MCP can use it.
- [LangChain #34292](https://github.com/langchain-ai/langchain/issues/34292) asks for `parse_docstring=True` by default: closed as not planned in June. A LangChain collaborator liked the idea, but it would break people whose docstrings aren't valid Google style.

The standalone `fastmcp` package is a different project from the official SDK. I only read [its docs](https://gofastmcp.com/docs/servers/tools): since 3.2.4 it parses Google, NumPy and Sphinx, an explicit description beats the docstring, and a bare string in `Annotated` counts. So if you move a server from `fastmcp` to the official SDK, bare strings should go from used to ignored. That's me putting the docs next to my test, I didn't run `fastmcp`.

## Does it make the model worse?

I don't know, and my test can't tell you. No real model was involved. What I found from others:

- A commenter on the MCP issue [tested 18 look-alike tools](https://github.com/modelcontextprotocol/python-sdk/issues/226#issuecomment-6681754196) on gpt-oss-20b. Parsed or raw, the right tool was picked 69 out of 72 times. With the parameter docs removed, 65. They didn't measure the arguments.
- Pamela Fox [compared schemas for one expense tool](https://blog.pamelafox.org/2026/03/do-stricter-mcp-tool-schemas-increase.html) on 17 example user messages. Her takeaway: models "mostly need clarity whenever there is ambiguity", and a string description can give them that.

Both are small. Going by them, I wouldn't rewrite docstrings just to move text from one place to the other. I would fix every line that's gone.

## Check your own tools

[tool_docstring_table.py](/notes/tool_docstring_table.py) runs all 12 docstrings through whatever you have installed. No API key, the LLM is a dummy on 127.0.0.1. The MCP part needs `mcp` 2.x.

```text python tool_docstring_table.py livekit
                                      google  numpy  sphinx  no-blank  bullets  wrong-name
livekit-agents                        param   param  param   param     text     param/GONE

                                      annotated  field  both   both-same  rule-last  recipe
livekit-agents                        GONE       param  Field  param      GONE       kept

Python 3.12.13 | livekit-agents 1.9.7
```

Add a case name, like `openai-agents rule-last`, and it prints the exact schema that was sent. To check a tool of your own, paste your function into the script, set `MINE` to it, and run `openai-agents mine`. That prints your schema. The table only looks for my example texts.

## Limits

- One version of each package, one small tool with two simple parameters. Nested models can behave differently.
- OpenAI Agents and Pydantic AI gave the same result on both OpenAI APIs, and LangChain gave the same split through Anthropic. google-genai ran in Gemini API mode only.
- For MCP this is what the server sends. What a client does with it before the model sees it is up to the client.

## Quick answers

### Does LangChain's @tool use the docstring for parameter descriptions?

Not by default. The whole docstring becomes the tool description. Use `@tool(parse_docstring=True)` with a valid Google-style docstring, or put the text in `Annotated[..., Field(description="...")]`.

### Does the MCP Python SDK parse docstrings?

No, not in 2.4.1. The raw docstring is the tool description, and parameters only get a description from `Field`. The standalone `fastmcp` package says in its docs that it does parse them.

### Which wins, the docstring or Field(description)?

`Field` won in 8 of my 11 setups. The docstring won in OpenAI Agents and in LangChain's two parsing routes. Write it in one place and you don't have to remember.

## Sources

- [MCP python-sdk issue 226: docstring to JSON schema](https://github.com/modelcontextprotocol/python-sdk/issues/226)
- [MCP Python SDK docs: tools](https://py.sdk.modelcontextprotocol.io/servers/tools/)
- [LangChain issue 34292: parse_docstring by default](https://github.com/langchain-ai/langchain/issues/34292)
- [OpenAI Agents SDK docs: tools](https://openai.github.io/openai-agents-python/tools/)
- [FastMCP docs: tools](https://gofastmcp.com/docs/servers/tools)
- [google-genai source: types.py](https://github.com/googleapis/python-genai/blob/main/google/genai/types.py)
- [Pamela Fox: Do stricter MCP tool schemas increase agent reliability?](https://blog.pamelafox.org/2026/03/do-stricter-mcp-tool-schemas-increase.html)
