---
name: What the model sees when a tool returns a screenshot
kind: Experiment
short: Return a screenshot from an agent tool and the model may get an image, 213,000 tokens of base64, or a line saying the output was omitted. I read the outgoing request in six frameworks.
metaTitle: Tool Returns Image as Base64 Text: Fix by Agent Framework
metaDesc: Your agent's tool returns a screenshot. Six frameworks tested on the real request: which send an image, which send 213,000 tokens of text, which drop it.
h1: Your agent's tool returns a screenshot: does the model see an image, base64 text or nothing?
published: 2026-12-26
updated: 2026-12-26
order: 82
group: Engineering
services: llm-application-development
related: agent-tool-return-value-python-repr-instead-of-json, mcp-tool-result-too-large-1048576-byte-limit, tool-docstring-args-description-sent-to-model-by-framework, ai-misreads-small-print-scanned-invoice-dpi-after-resizing
---

If your tool returns a base64 string or a data URL, the model gets text in every framework I tested. My 236 KB screenshot became about 213,000 tokens. To send a real image you need the framework's own image type, and even that isn't always enough: the OpenAI Agents SDK drops it on Chat Completions, LiveKit Agents refuses it, and google-genai's automatic function calling turns it back into text.

## What went out, by framework

I ran each framework's real agent loop against a dummy LLM server on my laptop and read the request it sent after the tool ran. The screenshot is made up: a generated 1280x800 PNG, 236,004 bytes, 314,672 characters as base64. "Image" means I decoded the image part and got the same bytes back.

^ What the model is sent. Captured on 25 December 2026, default settings. The base64 column covers a plain base64 string and a data URL. "Read" means I read the source and didn't run it. Also installed: langchain-core 1.9.6, langchain-anthropic 1.9.3, langchain-openai 1.8.11, litellm 1.115.0, mcp 2.4.1.
| Setup | Raw bytes | Base64 string | The framework's own image type | Image from an MCP server |
|---|---|---|---|---|
| Anthropic SDK 2.25.0, tool runner | a list of 236,004 numbers | text | image | image |
| google-genai 3.12.0, automatic function calling | text | text | **text** | **text** |
| LangChain 1.7.1 on Anthropic | text | text | image | image (read) |
| LangChain 1.7.1 on Chat Completions | text | text | image, in a place OpenAI documents as text only | same (read) |
| LangChain 1.7.1 on Responses | text | text | image | image (read) |
| LiveKit Agents 1.9.7 | **lost** | text | **lost** | **text** |
| OpenAI Agents SDK 0.30.0 on Chat Completions | text | text | **lost** | **lost** |
| OpenAI Agents SDK 0.30.0 on Responses | text | text | image | image |
| Pydantic AI 2.84.0 on Anthropic | text | text | image | image (read) |
| Pydantic AI 2.84.0 on Chat Completions | text | text | image, in a user message | same (read) |
| Pydantic AI 2.84.0 on Responses | text | text | image | image (read) |

With Pydantic AI on Gemini I only ran its own type. Gemini 3 gets the image inside the function response, Gemini 2.5 gets it as a separate part after it.

The dummy server accepts anything. It shows what your framework sends. It can't show whether the real API would reject it, or how well the model reads it.

## What the text version costs

^ The same screenshot, three ways. The text rows are counted with tiktoken's o200k_base. Other models use other tokenizers.
| Sent as | Characters | Tokens |
|---|---|---|
| base64 text | 314,672 | 213,035 |
| Python's text for raw bytes | 683,305 | 387,574 |
| real image on Claude | | 1,334 |

The last row is arithmetic. Anthropic's docs give [⌈width / 28⌉ × ⌈height / 28⌉](https://platform.claude.com/docs/en/build-with-claude/vision) visual tokens, so 46 × 29. By that count, text is about 160 times more here, and it stays in the history for every later call. My image has a block of random noise in it. Yours will compress differently, so measure your own.

## What each API accepts in a tool result

^ From the official docs, opened on 25 December 2026
| API | Image inside the tool result? |
|---|---|
| Anthropic Messages | [Yes](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls), as an `image` block |
| Gemini generateContent | [Yes, for Gemini 3](https://aistudio.google.com/docs/function-calling?generate-content=true), in `functionResponse.parts` |
| OpenAI Chat Completions | [No](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create): "For tool messages, only type `text` is supported." |
| OpenAI Responses | [Yes](https://developers.openai.com/api/reference/resources/responses/methods/create), as `input_image` in `function_call_output` |

That third row explains half of my first table. The frameworks each do something different on Chat Completions. Pydantic AI moves the image to a user message, wrapped in tags that name the tool. The OpenAI Agents SDK removes it. LangChain sends it inside the tool message anyway. A comment in LiteLLM's source says providers "either reject or silently ignore media placed there".

## The quiet one: OpenAI Agents SDK on Chat Completions

Return only a `ToolOutputImage` and the model gets the words `[tool output omitted]`. At least the SDK logs a warning.

Return text plus an image and it's worse. The text goes through, the image is gone, and nothing is logged. An MCP tool that returns a caption and a screenshot does exactly this. The model reads "Login page" and has no idea there was a picture.

The warning mentions `preserve_tool_output_all_content=True`. You can't set that on `OpenAIChatCompletionsModel`, it never passes the flag on. [Someone asked for the option](https://github.com/openai/openai-agents-python/issues/5228) in September and closed it themselves 21 minutes later, because the Responses model worked for them. The other setting, `strict_feature_validation=True`, raises an error for the image-only case. For text plus image it stayed silent too when I tried it.

What works: `OpenAIResponsesModel`. Or `LitellmModel`, which does set the flag. With an `openai/` model, LiteLLM then moved the image to a user message.

## Near misses that turn an image into text

These look right and aren't. I ran all of them.

^ One small difference, and the image is gone
| Framework | You return | What is sent |
|---|---|---|
| Anthropic SDK | one image block, not in a list | `["type", "source"]`, just the dict's keys |
| Anthropic SDK | an MCP ImageContent object | a list of key and value pairs, not a block |
| LangChain | one image block, not in a list | the block as JSON text |
| LangChain | an MCP-style dict in a list | an undocumented block on Anthropic and Chat Completions, JSON text on Responses |
| MCP server | `{"shot": Image(...)}` | `<mcp.server...Image object at 0x...>` |
| MCP server | raw bytes | `Error executing tool screenshot` |
| OpenAI Agents SDK | `{"shot": ToolOutputImage(...)}` | Python text with the base64 inside |
| Pydantic AI | `{"shot": BinaryContent(...)}` | JSON text with the base64 inside |

The pattern: the image has to be an item in a top-level list. If the framework has its own image class, that object can also be the return value itself. Put it one level deeper and you're back to [whatever the framework does with a normal object](/notes/agent-tool-return-value-python-repr-instead-of-json).

## Return this instead

`png` is your bytes, `b64` is `base64.b64encode(png).decode()`.

```python one line per framework
# Anthropic SDK tool runner
return [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}}]

# LangChain. The list matters. With OpenAI, set use_responses_api=True on ChatOpenAI
return [{"type": "image", "base64": b64, "mime_type": "image/png"}]

# MCP server
return Image(data=png, format="png")        # from mcp.server.mcpserver import Image

# OpenAI Agents SDK, with OpenAIResponsesModel
return ToolOutputImage(image_url=f"data:image/png;base64,{b64}")

# Pydantic AI
return BinaryContent(data=png, media_type="image/png")
```

Two frameworks need more work.

**google-genai.** Automatic function calling puts whatever you return under `response["result"]`, which is plain JSON. `Part.from_bytes` and `FunctionResponsePart` end up there too, as base64. So turn it off with `AutomaticFunctionCallingConfig(disable=True)`, run the tool yourself, and build the answer:

```python google-genai, function response by hand
types.Part.from_function_response(
    name=call.name, id=call.id,
    response={"output": "Login page"},
    parts=[types.FunctionResponsePart.from_bytes(data=png, mime_type="image/png")],
)
```

That sent a real image. The docs also let you point at the image from `response` with `$ref` and a matching `display_name`. I'd leave that out: in [this open issue](https://github.com/googleapis/python-genai/issues/2268) from April the names match and the API answered 400 anyway. A reply on the issue says they reproduced it.

**LiveKit Agents.** A tool result is stored as a string there. Returning `ImageContent` gives the model "the tool returned an invalid output". Put the image in the chat context and return a sentence:

```python LiveKit Agents, inside your Agent class
@function_tool
async def screenshot(self) -> str:
    """Take a screenshot."""
    ctx = self.chat_ctx.copy()
    ctx.add_message(role="user", content=[ImageContent(image=f"data:image/png;base64,{b64}")])
    await self.update_chat_ctx(ctx)
    return "Screenshot taken. It is in the message with the image."
```

In my run the image landed in a user message right after the tool result. In February a maintainer called [a version of this workaround](https://github.com/livekit/agents/issues/4893) the only way at the moment. One catch: the model now sees the screenshot as something the user sent. If the page contains instructions, that's a prompt injection risk, so say in the text where the image came from.

There's one exception. LiveKit's Anthropic formatter parses a tool string that holds a JSON list back into blocks. A `json.dumps` of the Anthropic image block above came out as a real image when I ran that formatter alone. It ties your tool to one provider, so I'd use the chat context.

## MCP: the server is usually fine

`Image(data=png)` left my MCP server as a proper image block every time, once, with no second copy. What happens next is up to the client.

- **Anthropic's `async_mcp_tool`** and **OpenAI Agents on Responses** pass it on as an image.
- **Anthropic's MCP connector**, where the API calls the server for you, is a different path that I read about and didn't run. [Since 18 December 2026](https://claude.com/changelog/mcp-tool-images-on-the-messages-api) it passes the image on if you send the beta header `mcp-client-2026-11-21`. Before that Claude got a line of text.
- **google-genai** with an MCP session as a tool dumps the whole result object into JSON.
- **LiveKit** serializes the block to text. The source has a `TODO: handle images & binary messages` on that line, on the main branch too. You can pass your own `tool_result_resolver`, but its output still ends up as a string.
- **LangChain's and Pydantic AI's MCP clients** need the `fastmcp` package, which I didn't have. Their source converts the block into their own image type, so the first table applies.

If the server's tool is annotated `-> str` and returns base64, the client gets it twice, in `content` and in `structuredContent`. Without the annotation it came once. google-genai forwarded both copies: 629,483 characters. You can also [hit the 1 MiB limit at half the size](/notes/mcp-tool-result-too-large-1048576-byte-limit).

## Why it happens, file and line

^ Where the decision is made, in the versions above
| Package | File and line | What it does |
|---|---|---|
| anthropic | `lib/tools/_tool_dispatch.py` 293 | `list(content)` on anything that isn't a string |
| google-genai | `_extra_utils.py` 425 to 434 | wraps the result as `{"result": ...}`, never fills `parts` |
| langchain-core | `tools/base.py` 1449 to 1468 | only a string, or a sequence of known blocks, counts as content |
| livekit-agents | `llm/utils.py` 909 and 1023 | allows basic Python types, then `str(output)` |
| livekit-agents | `llm/mcp.py` 98 to 100 | dumps MCP blocks to JSON text |
| openai-agents | `models/chatcmpl_converter.py` 920 to 937 | keeps only text parts, placeholder if none are left |
| openai-agents | `agents/items.py` 1068 | `str(output)` for anything that isn't a known output type |
| pydantic-ai | `messages.py` 2931 | writes "See file ..." and moves the image to a user message |

## Is it a bug in my app or in the framework?

Look at the request. The model's answer can't tell you what was sent. State of the reports I opened, on 25 December 2026:

- [anthropic-sdk-python #1671](https://github.com/anthropics/anthropic-sdk-python/issues/1671): open. MCP images reach the model as text, 589,457 characters in one result. That's Managed Agents, where Anthropic runs the loop, not the tool runner I tested.
- [copilot-for-eclipse #465](https://github.com/microsoft/copilot-for-eclipse/issues/465): open, no replies. An MCP image goes out as base64 text.
- [cherry-studio #23967](https://github.com/CherryHQ/cherry-studio/issues/23967): open. About 170,000 tokens per screenshot. The project's bots checked the current code and found the image going out as an image, so the cause isn't settled.
- [livekit/agents #4893](https://github.com/livekit/agents/issues/4893): open since February. [One pull request](https://github.com/livekit/agents/pull/4954) was closed unmerged, [another](https://github.com/livekit/agents/pull/5087) is open.

## Check your own versions

[tool_image_table.py](/notes/tool_image_table.py) runs all of this against what you have installed. One file, no API key, and the LLM is a dummy on 127.0.0.1. I ran it with outside traffic blocked. It skips what it can't find, and the MCP rows need `mcp` 2.x. Its token numbers are estimates from the ratios I measured above.

```text python tool_image_table.py "openai-agents, Chat" (first section, lines shortened)
== openai-agents, Chat Completions (openai-agents 0.30.0)
  raw bytes                    TEXT             683,305 chars, ~388,000 tokens
  base64 string                TEXT             314,672 chars, ~213,000 tokens
  data URL string              TEXT             314,694 chars, ~213,000 tokens
  MCP-style dict               TEXT             314,726 chars, ~213,000 tokens
  MCP ImageContent object      TEXT             314,741 chars, ~213,000 tokens
  ToolOutputImage              MISSING          model gets: '[tool output omitted]'
  [ToolOutputText, Image]      MISSING          model gets: 'Login page, 1280x800'
  {'shot': ToolOutputImage}    TEXT             314,774 chars, ~213,000 tokens
```

I tested one version of each package and one PNG. LiveKit ran with its own Inference LLM class, which speaks Chat Completions, not with the separate provider plugins. In Node I only checked two things: `runTools` in the official `openai` package (6.49.0) and LiveKit's function that builds tool output (1.12.1). Both turn everything into a string. A 236 KB `Buffer` became 839,581 characters.

## Quick answers

### Why does my agent say it can't see the screenshot?

Most likely the image went out as base64 text or was dropped. Log the request body after the tool call and look for an image part: `image` on Anthropic, `input_image` on OpenAI Responses, `inlineData` on Gemini. If the base64 sits inside a text field, the model got text.

### Can a tool return an image with OpenAI Chat Completions?

Not inside the tool message, according to OpenAI's API reference: only text is supported there. Use the Responses API, or send a short text result and put the image in a user message after it.

### Does an MCP image reach the model as an image?

The server sends a real image block, but the client decides. In my tests Anthropic's helper and the OpenAI Agents SDK on Responses kept it as an image. google-genai and LiveKit Agents turned it into text, and OpenAI Agents on Chat Completions dropped it.

## Sources

- [Anthropic docs: handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- [Anthropic docs: vision, resolution and token cost](https://platform.claude.com/docs/en/build-with-claude/vision)
- [Gemini docs: function calling with generateContent](https://aistudio.google.com/docs/function-calling?generate-content=true)
- [Claude changelog: images through the MCP connector, 18 December 2026](https://claude.com/changelog/mcp-tool-images-on-the-messages-api)
- [OpenAI API reference: create chat completion](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)
- [OpenAI API reference: create a model response](https://developers.openai.com/api/reference/resources/responses/methods/create)
- [OpenAI Agents SDK issue 5228: keep image content in tool outputs](https://github.com/openai/openai-agents-python/issues/5228)
- [LiveKit Agents issue 4893: ImageContent in tool return value](https://github.com/livekit/agents/issues/4893)
- [LiveKit Agents pull request 4954: multimodal tool outputs](https://github.com/livekit/agents/pull/4954)
- [LiveKit Agents pull request 5087: FileContent and ToolOutput](https://github.com/livekit/agents/pull/5087)
- [Google Gen AI SDK issue 2268: multimodal function responses](https://github.com/googleapis/python-genai/issues/2268)
- [Anthropic SDK issue 1671: MCP images reach the model as text](https://github.com/anthropics/anthropic-sdk-python/issues/1671)
- [Copilot for Eclipse issue 465: MCP images sent as base64 text](https://github.com/microsoft/copilot-for-eclipse/issues/465)
- [Cherry Studio issue 23967: 170k tokens per screenshot](https://github.com/CherryHQ/cherry-studio/issues/23967)
