---
name: What zero data retention leaves out
kind: Tool
short: Which AI agent features keep customer data even with zero data retention, by provider, with the sentence in the docs that decides it and the setting to change.
metaTitle: Zero Data Retention: AI Features That Still Store Data
metaDesc: Files, batches, web search, code execution, MCP, voice: what five AI APIs keep under zero data retention, with quotes, settings and a code scanner.
h1: Zero data retention: which AI agent features still store customer data?
published: 2026-12-26
updated: 2026-12-26
order: 49
group: Engineering
services: llm-application-development, architecture-review, ai-automation
related: ai-agent-traces-customer-data-default-settings, questions-to-ask-ai-consultant, ai-agent-handover-what-can-be-transferred, mask-customer-data-before-llm-what-gets-through, delete-customer-data-from-ai-agent-what-stays, how-long-to-keep-ai-agent-call-recordings-transcripts-logs
---

Uploaded files, batch jobs and hosted agents are the usual ones. Zero data retention (ZDR) covers a list of features, not everything your key can call. Depending on the provider, web search, code execution, remote MCP, stored conversations and voice sessions can keep data too. Anthropic and OpenAI both say ZDR doesn't stop you from using a feature that stores. The table shows which, and the script finds them in your code.

## The matrix

I read each provider's own pages on 25 December 2026. This is what the docs say. It isn't proof of what is really stored, because I can't see inside a provider. "Not stated" means I found no retention sentence for that feature on the pages I read. Don't read it as "nothing is stored".

^ With ZDR in place, or with the ZDR settings the docs describe. Quotes, links and settings for every cell are further down.
| Building block | Anthropic | Google Cloud | Google Gemini API | Mistral | OpenAI |
|---|---|---|---|---|---|
| Files | Stored until deleted | Not stated | Stored, 48 hours | Stored | Stored until deleted |
| Batches | Stored, 29 days | In your own bucket | **Logged by default** in newer projects | Stored | Stored, files 30 days by default |
| Web search or grounding | **Depends on the version** | Stored, up to 3 days | Stored, 30 days | Not stated | Not stated |
| Code execution | Stored, up to 30 days. Files it saves: until deleted | Not stated | Not stated | Not stated | Temporary, until the container expires |
| Remote MCP or connectors | Stored | Not stated | Not stated | Not stated | OpenAI covered, the server isn't |
| Stored conversations or responses | Covered, except message threads (up to 1 hour) | **Stored unless `store=false`**, 7 days | **Stored unless `store=false`**, 55 days | **Stored by default**, outside ZDR | Responses covered. Conversations stored. Background mode temporary |
| Prompt caching | Covered | **Up to 24 hours on disk** on some models | Gemini 4: up to 12 hours on disk without an exception | Not stated | Covered, up to 24 hours on GPU machines |
| Managed agents | Stored until deleted | Deep Research: stored, 7 days | Stored, no ZDR | Stored | Stored until deleted |
| Realtime or voice | Not stated | Only with session resumption, 24 hours | Only with session resumption, 24 hours | Not stated | Sessions covered. Saved custom voices aren't |
| Abuse monitoring | Flagged content, up to 2 years | Depends on model and contract | 55 days | Not stated | Left out, with exceptions |

Google is in there twice because its two APIs have different rules. With Google Search grounding, the Gemini API keeps prompts, context and output for 30 days. Google Cloud keeps queries derived from the prompt, plus context, for up to 3 days. "Google Cloud" here is the Gemini platform, the former Vertex AI. If you call Claude or OpenAI models through a cloud, other rules can apply. Anthropic's page says which cloud versions it covers. I haven't covered those here, or Azure and Amazon Bedrock.

The whole thing with quotes is also a spreadsheet: [zdr-feature-matrix.csv](/notes/zdr-feature-matrix.csv). Handy for a security questionnaire.

## Four ways to lose it without noticing

**Usually nothing stops the call.** Anthropic's page says ["don't rely on the API to block the feature"](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention), and that the data then "falls outside your arrangement". OpenAI's says features marked No ["may still store application state, even if Zero Data Retention is enabled"](https://developers.openai.com/api/docs/guides/your-data). So a new feature can move data out of ZDR in one commit, and the request just works.

**A version number decides.** Claude's `web_search_20250305` is eligible for ZDR. `web_search_20260209` and later aren't by default, because they [run code execution inside](https://platform.claude.com/docs/en/agents-and-tools/tool-use/server-tools). One line fixes it:

```json web search that stays eligible for ZDR
{
  "type": "web_search_20260209",
  "name": "web_search",
  "allowed_callers": ["direct"]
}
```

**A default changed for new projects.** On the paid Gemini API, plain `generateContent` calls are [stored by default in projects created from 26 October 2026](https://aistudio.google.com/docs/logs-datasets), for 55 days unless you shorten it. Older projects keep it off unless someone turned it on. Same code, new project, different answer. Google's [zero data retention page](https://aistudio.google.com/docs/zdr) didn't mention this one when I read it. Send `store: false` (the Python SDK needs 2.33.0 or later for that), or turn logging off in AI Studio.

**The key belongs to the wrong project.** At OpenAI, each project can [inherit ZDR or set it to None](https://developers.openai.com/api/docs/guides/your-data). At Anthropic, ZDR is [enabled per organisation](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention), and one workspace can be switched to 30-day retention for all its requests, for example to use Claude Opus 5.6, which requires it unless you qualify for an exception. "We have ZDR" is about an account. Your agent uses a key.

## Find it in your code

[zdr_grep.py](/notes/zdr_grep.py) is one file, standard library only, and it sends nothing anywhere. I ran it on a small made-up support bot:

```text python3 zdr_grep.py .
SETTING support_bot.py:10  Anthropic, web search or fetch
        add "allowed_callers": ["direct"] to the tool
STORES  support_bot.py:16  OpenAI, files
        send the content inline, or set expires_after and delete it
STORES  support_bot.py:18  OpenAI, background mode
        leave background off
1 files read, 3 found
```

It left out the `web_fetch` tool that has the setting, and a batch call that was only a comment. The upload is the one that matters most here, because it has no `expires_after`, so that transcript stays until someone deletes it.

`STORES` means the docs put it outside ZDR or say it keeps data. `SETTING` means one setting decides, and the script can't see the safe value. It exits with 1 when it finds something, so you can run it on every pull request.

A plain grep for `files.create` also finds Google Drive and Stripe. So the script only counts a call like that when the file names the AI provider, and tells you how many it skipped. `--loose` shows them. `--selftest` runs it on made-up files: 40 lines that must be found and 60 that must not. When I removed any single rule, that test failed. I also checked its OpenAI, Anthropic and Google method names against the installed Python SDKs (openai 3.76.1, anthropic 2.25.0, google-genai 3.12.0). The Mistral names come from the docs only.

What it can't see:

- Settings in a console, like Gemini project logging or an OpenAI project without ZDR.
- Calls made inside a library. LangChain, LiteLLM and the agent SDKs build the request for you.
- Gemini called through its OpenAI-compatible address. Google's page says [those calls are logged too](https://aistudio.google.com/docs/logs-datasets).
- Folders like `node_modules`, `vendor`, `build` and `dist`. It skips them, and it skips itself.
- Values put together at runtime, such as `store=settings.STORE`. It reports those so you can look.
- Go, Java, C#, Ruby, PHP and notebooks. It says so and exits with 2 if it found nothing else.

An empty result means these patterns weren't in the code. It doesn't mean nothing is stored.

## The sentence behind every cell

Read on 25 December 2026. The quotes are copied from the linked page, with formatting removed.

### Anthropic (Claude API)

^ Anthropic (Claude API), read 25 December 2026
| Building block | What the page says | What to change |
|---|---|---|
| Files | ["Files retained until explicitly deleted or they reach their configured expiration."](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention) | Send the content inline, or call `DELETE /v1/files/{file_id}`. `expires_in_seconds` is described as "not a guaranteed-deletion control" |
| Batches | ["Batch processing stores request and response data for up to 29 days after batch creation."](https://platform.claude.com/docs/en/build-with-claude/batch-processing) | Use `/v1/messages`, or `DELETE /v1/messages/batches/{batch_id}` once you have the results |
| Web search or grounding | ["The _20260209 and later versions with dynamic filtering are not ZDR-eligible by default because dynamic filtering relies on code execution internally."](https://platform.claude.com/docs/en/agents-and-tools/tool-use/server-tools) | `"allowed_callers": ["direct"]` on the tool |
| Code execution | ["Container data, including execution artifacts, uploaded files, and outputs, is retained for up to 30 days."](https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool) | No switch. Run the code in your own sandbox. Files it creates in the Files API "persist until you delete them" |
| Remote MCP or connectors | ["The MCP connector is not covered by ZDR arrangements."](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector) | Leave out `mcp_servers` and connect to the MCP server from your own code |
| Stored conversations or responses | ["Message threads are not ZDR eligible."](https://platform.claude.com/docs/en/build-with-claude/message-threads) | Leave out `thread` and send the whole conversation |
| Prompt caching | ["Prompt caching (both automatic and explicit) is ZDR eligible."](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) | None needed |
| Managed agents | ["Sessions are stateful resources; transcripts persist until you delete them."](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention) | Delete sessions, or self-host Managed Agents (the exception, under Legacy ZDR) |
| Realtime or voice | [Not stated](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention). I found no realtime voice API in the docs index | Ask the provider |
| Abuse monitoring | ["As a result, if a chat or session is flagged, Anthropic may retain inputs and outputs for up to 2 years."](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention) | No switch |

### Google Cloud (Gemini platform)

^ Google Cloud (Gemini platform), read 25 December 2026
| Building block | What the page says | What to change |
|---|---|---|
| Files | [Not stated](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/zero-data-retention) | Ask the provider |
| Batches | ["When a batch inference job completes, the output is stored in the Cloud Storage bucket that you specified when you created the job."](https://docs.cloud.google.com/gemini/platform/models/consumption-options/batch-inference/new-job-from-cloud-storage) | Delete the input and output yourself. The same page warns that soft delete keeps deleted content in the bucket |
| Web search or grounding | ["There is no way to disable the storage of this information if you use Grounding with Google Search."](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/zero-data-retention) | Use `enterpriseWebSearch` (Web Grounding for Enterprise) instead of `googleSearch` |
| Code execution | Not stated on the ZDR page. ["Files created or modified during one turn don't persist across subsequent turns or sessions."](https://docs.cloud.google.com/gemini/platform/models/tools/code-execution) | None given. For the separate Sandbox API: don't use it |
| Remote MCP or connectors | [Not stated](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/zero-data-retention) | Ask the provider |
| Stored conversations or responses | ["If you do not specify a value for store, it defaults to true for all models."](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/zero-data-retention) | `store=false` on every Interactions API call. The [developer guide](https://docs.cloud.google.com/gemini/platform/models/capabilities/interactions/developer-guide) gives the 7 days, and names an organisation policy: `constraints/vertexai.disableAPIStorage` |
| Prompt caching | ["On models that support durable caching, when in-memory cache capacity is exhausted, Google stores derived cache data (key-value representations computed from your inputs) in durable storage within the Gemini platform serving environment."](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/zero-data-retention) | `"retentionType": "EPHEMERAL"` or `"disableCache": true` in the project's `cacheConfig` |
| Managed agents | ["This feature cannot be disabled when using the Deep Research agent."](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/zero-data-retention) | Delete the session early, or don't use it |
| Realtime or voice | ["To achieve zero data retention, do not enable this feature."](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/zero-data-retention) | Leave out `sessionResumption` |
| Abuse monitoring | ["These logs are stored securely inside the customer's environment for up to 30 days."](https://docs.cloud.google.com/gemini/platform/models/safety/abuse-monitoring) | No switch. Ask which contract you're on and whether the model is a Google Frontier Model |

### Google Gemini API

^ Google Gemini API, read 25 December 2026
| Building block | What the page says | What to change |
|---|---|---|
| Files | ["Files are automatically deleted after 48 hours."](https://aistudio.google.com/docs/files) | Send the content inline, or call `files.delete` |
| Batches | ["Stores requests by default for projects created on or after October 26, 2026."](https://aistudio.google.com/docs/logs-datasets) | `store: false` inside each request, or turn logging off for the project in AI Studio |
| Web search or grounding | ["There is no way to disable the storage of this information if you use Grounding with Google Search."](https://aistudio.google.com/docs/zdr) | No switch. Leave out `google_search` and `google_maps` |
| Code execution | [Not stated](https://aistudio.google.com/docs/zdr) | Ask the provider |
| Remote MCP or connectors | [Not stated](https://aistudio.google.com/docs/zdr). Remote MCP runs on the Interactions API, which stores by default | Ask the provider |
| Stored conversations or responses | ["By default, the Interactions API enables state storage."](https://aistudio.google.com/docs/zdr) | `store=false` on Interactions and on `generateContent` |
| Prompt caching | ["Projects with an approved zero data retention exception are opted out of durable storage"](https://aistudio.google.com/docs/zdr) | Get the exception, and leave out `cached_content`. From 12 January 2027 a keyed hash of each cached prefix is also kept, for up to 48 hours |
| Managed agents | ["Managed Agents do not support zero data retention."](https://aistudio.google.com/docs/zdr) | No switch. `store: false` is rejected |
| Realtime or voice | ["To achieve zero data retention, do not configure SessionResumptionConfig."](https://aistudio.google.com/docs/zdr) | Leave out `SessionResumptionConfig`. The newer Live Interactions API [requires `store: false`](https://aistudio.google.com/docs/live-api/session-management) and keeps state in memory for up to 24 hours |
| Abuse monitoring | ["Google retains the following data for fifty-five (55) days for the purposes of detecting and preventing violations of the Prohibited Use Policy"](https://aistudio.google.com/docs/usage-policies) | No switch in the docs. For guaranteed ZDR they send you to Google Cloud |

### Mistral

^ Mistral, read 25 December 2026
| Building block | What the page says | What to change |
|---|---|---|
| Files | ["For example, the Files API stores uploaded files and is outside the scope of ZDR."](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention) | Send the content inline, or call `DELETE /v1/files/{file_id}` |
| Batches | ["ZDR does not apply to: ... Batch processing files"](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention) | Use the normal endpoint |
| Web search or grounding | [Not stated](https://docs.mistral.ai/studio/agents/agent-tools/websearch). This tool only runs in Conversations and Agents, both on the "does not apply" list | Ask the provider |
| Code execution | [Not stated](https://docs.mistral.ai/studio/agents/agent-tools/code-interpreter). This tool only runs in Conversations and Agents, both on the "does not apply" list | Ask the provider |
| Remote MCP or connectors | [Not stated](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention) | Ask the provider |
| Stored conversations or responses | ["You can also opt out from the automatic storing with store=False; this will make the new history not being stored on our cloud."](https://docs.mistral.ai/studio/agents/agents-api) | `store=False`, or keep the history yourself on `/v1/chat/completions` or `/v1/responses` |
| Prompt caching | [Not stated](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention) | Ask the provider |
| Managed agents | ["Mistral stores each session, and any of your processes can find it again by its id."](https://docs.mistral.ai/studio/agents/learn/sessions) | Run the agent in your own process on a covered endpoint |
| Realtime or voice | [Not stated](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention). File transcription and speech are on the covered list. Realtime and Voice Agents aren't named on either list | Ask the provider |
| Abuse monitoring | [Not stated](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention) | Ask the provider |

### OpenAI

^ OpenAI, read 25 December 2026
| Building block | What the page says | What to change |
|---|---|---|
| Files | [`/v1/files`](https://developers.openai.com/api/docs/guides/your-data): "Until deleted" under application state, "No" under Zero Data Retention eligible | Send the content inline, or set `expires_after` and delete it |
| Batches | [`/v1/batches`](https://developers.openai.com/api/docs/guides/your-data): "Until deleted" under application state, "No" under Zero Data Retention eligible. The [file reference](https://developers.openai.com/api/reference/resources/files/methods/create) says batch files expire after 30 days by default | Use the normal endpoint, or set `output_expires_after` (1 hour to 30 days) and delete the files |
| Web search or grounding | [Not stated](https://developers.openai.com/api/docs/guides/your-data). The page covers web search for HIPAA only, not retention | Ask the provider |
| Code execution | ["Container data is deleted when the container expires or is explicitly deleted."](https://developers.openai.com/api/docs/guides/your-data) | Delete the container. It expires after 20 unused minutes |
| Remote MCP or connectors | ["MCP servers are third-party services, and data sent to an MCP server is subject to their data retention and data residency policies."](https://developers.openai.com/api/docs/guides/tools-connectors-mcp) | Ask whoever runs the server |
| Stored conversations or responses | ["Background mode temporarily stores response data even when you set store to false or use Zero Data Retention."](https://developers.openai.com/api/docs/guides/background) | Don't use `/v1/conversations`, leave `background` off |
| Prompt caching | ["All prompt caching features are compatible with Zero Data Retention (ZDR)."](https://developers.openai.com/api/docs/guides/prompt-caching) | `prompt_cache_retention: "in_memory"`. With ZDR it's already the default on models that allow both. `gpt-5.5` rejects it, and GPT-5.6 and later use a different setting that doesn't change the 24 hours |
| Managed agents | ["The Agents API currently supports data residency only in the United States and does not support Zero Data Retention (ZDR)."](https://developers.openai.com/api/docs/guides/agents-api/overview) | Set `expires_after` on the session and delete it. A self-hosted sandbox doesn't change this |
| Realtime or voice | ["If your project uses ZDR, the API overrides store: true with store: false."](https://developers.openai.com/api/docs/guides/data-residency) | None needed. That sentence is about `/v1/live/sessions`. `/v1/realtime` is [listed as eligible](https://developers.openai.com/api/docs/guides/your-data) too. The same page has custom voices (`/v1/audio/voices`) as "Until deleted" and not eligible, and audio output from `/v1/chat/completions` stored for up to 24 hours |
| Abuse monitoring | ["If the classifier detects potential CSAM content, the image will be retained for manual review, even if Zero Data Retention, Modified Abuse Monitoring, or Private Retention with PSP is enabled."](https://developers.openai.com/api/docs/guides/your-data) | No switch. OpenAI also reserves the right to take a model out of ZDR for a specific customer, with written notice |

Three notes on these tables:

- **Google Cloud's abuse logs depend on the model and the contract.** The 30-day sentence is for "Google Frontier Models", which include Gemini Helium, Neon and Carbon. The [same page](https://docs.cloud.google.com/gemini/platform/models/safety/abuse-monitoring) says those logs "adhere to ZDR standards" for customers with a Cloud Master Agreement. For other Gemini models, prompts that look suspicious may be logged for up to 90 days, and Master Agreement customers are exempt by default.
- **The Gemini API page talks about "an approved zero data retention exception"**, but I didn't find how to apply for one. For guaranteed ZDR it tells you to use Google Cloud.
- **Running MCP or code yourself is my reading, not a quote.** If your own code calls the MCP server and passes the result on as a normal tool result, the provider's hosted connector isn't involved. Your logs and the MCP server still are.

## Questions to ask the builder

Send these to whoever says "we have zero data retention":

1. Which provider, organisation and project does the production key belong to? Show me the retention setting on that one.
2. Which rows of the matrix does the agent use?
3. For each one: what's kept, for how long, and what deletes it?
4. Which outside services get customer text through MCP or web search?
5. Do you send the storage setting on every call, or trust the default?
6. What stops someone from adding a feature that stores data next month?
7. If a customer asks for deletion, which IDs do you need, and do you save them?

Question 7 catches people. You can't delete an uploaded file or a session if nobody kept its ID.

ZDR also says nothing about copies on your side. Traces are the big one, and [they have their own defaults and settings](/notes/ai-agent-traces-customer-data-default-settings).

## What this isn't

- It isn't legal advice. Your contract wins over any docs page, and it can be stricter or looser.
- It isn't a ranking. A feature that keeps your file is doing its job. "Not stated" can just mean the page is short.
- It will go out of date. Check the linked page before you sign something.
- I left out fine-tuning, evals, vector stores, hosted skills, ChatKit, image generation and consumer apps. The script does flag OpenAI vector stores.
- For Anthropic I read the older arrangement, now called Legacy ZDR. There's a newer one in beta where safety data goes to your own storage.

## Quick answers

### Does store=false mean zero data retention?

No. It stops one stored copy, the response or conversation. Abuse monitoring logs, uploaded files and batch jobs are separate. At OpenAI, those logs can hold prompts and responses for up to 30 days by default unless you're approved for ZDR or Modified Abuse Monitoring.

### Does ZDR cover prompt caching?

At Anthropic and OpenAI, yes, their docs say so. OpenAI may still keep encrypted cache data on its GPU machines for up to 24 hours. On Google Cloud, supported Gemini models can also write cache data to disk, and you turn that off per project. Mistral's ZDR page doesn't mention it.

### Is a remote MCP server covered by my ZDR agreement?

Not the server. OpenAI says data sent to it follows that server's own retention policy. At Anthropic, the MCP connector itself is outside ZDR as well.

## Sources

- [Anthropic: API and data retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)
- [Anthropic: batch processing](https://platform.claude.com/docs/en/build-with-claude/batch-processing)
- [Anthropic: files, expiration and deletion](https://platform.claude.com/docs/en/build-with-claude/files)
- [Anthropic: server tools, ZDR and allowed_callers](https://platform.claude.com/docs/en/agents-and-tools/tool-use/server-tools)
- [Anthropic: code execution tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool)
- [Anthropic: MCP connector](https://platform.claude.com/docs/en/agents-and-tools/mcp-connector)
- [Anthropic: message threads](https://platform.claude.com/docs/en/build-with-claude/message-threads)
- [Anthropic: prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- [Google Cloud: Gemini platform and zero data retention](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/zero-data-retention)
- [Google Cloud: abuse monitoring](https://docs.cloud.google.com/gemini/platform/models/safety/abuse-monitoring)
- [Google Cloud: Gemini batch jobs](https://docs.cloud.google.com/gemini/platform/models/consumption-options/batch-inference/new-job-from-cloud-storage)
- [Google Cloud: code execution](https://docs.cloud.google.com/gemini/platform/models/tools/code-execution)
- [Google Cloud: Interactions API guide](https://docs.cloud.google.com/gemini/platform/models/capabilities/interactions/developer-guide)
- [Google Cloud: Web Grounding for Enterprise](https://docs.cloud.google.com/gemini/platform/models/tools/grounding/web-grounding-enterprise)
- [Google Gemini API: zero data retention](https://aistudio.google.com/docs/zdr)
- [Google Gemini API: logs and datasets](https://aistudio.google.com/docs/logs-datasets)
- [Google Gemini API: Interactions, storage and retention](https://aistudio.google.com/docs/interactions-overview)
- [Google Gemini API: live session management](https://aistudio.google.com/docs/live-api/session-management)
- [Google Gemini API: files](https://aistudio.google.com/docs/files)
- [Google Gemini API: abuse monitoring](https://aistudio.google.com/docs/usage-policies)
- [Mistral: zero data retention](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention)
- [Mistral: Agents and Conversations](https://docs.mistral.ai/studio/agents/agents-api)
- [Mistral: web search tool](https://docs.mistral.ai/studio/agents/agent-tools/websearch)
- [Mistral: code interpreter tool](https://docs.mistral.ai/studio/agents/agent-tools/code-interpreter)
- [Mistral: agent sessions](https://docs.mistral.ai/studio/agents/learn/sessions)
- [OpenAI: data controls and retention by endpoint](https://developers.openai.com/api/docs/guides/your-data)
- [OpenAI: background mode](https://developers.openai.com/api/docs/guides/background)
- [OpenAI: batch](https://developers.openai.com/api/docs/guides/batch)
- [OpenAI: file upload reference, default expiry](https://developers.openai.com/api/reference/resources/files/methods/create)
- [OpenAI: code interpreter, container expiry](https://developers.openai.com/api/docs/guides/tools-code-interpreter)
- [OpenAI: remote MCP and connectors](https://developers.openai.com/api/docs/guides/tools-connectors-mcp)
- [OpenAI: prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)
- [OpenAI: Agents API](https://developers.openai.com/api/docs/guides/agents-api/overview)
- [OpenAI: data residency, live sessions](https://developers.openai.com/api/docs/guides/data-residency)
