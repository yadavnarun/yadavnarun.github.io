---
name: Fixed article, old answer
kind: Debugging
short: Documented sync times from nine vendors, the five places an old help article hides, and a marker-sentence test that narrows down which one you have.
metaTitle: AI Agent Still Giving Old Answers After an Article Update
metaDesc: How long nine vendors say a changed help article takes to reach the AI agent, and five reasons the old answer stays. With a test and a sheet.
h1: We updated our help article. Why is the AI agent still giving the old answer?
published: 2026-12-25
updated: 2026-12-25
order: 77
group: Engineering
services: ai-automation, llm-application-development
related: ai-agent-shows-wrong-customer-data, ai-agent-test-cases, delete-customer-data-from-ai-agent-what-stays
---

Most agents answer from a copy of your article, and the copy updates on its own schedule. Depending on the platform and the source, the docs say anything from immediately to every 14 days, or monthly if somebody picked that, and some sources wait until you do it by hand. If that time has passed, look for a second copy of the old text, an old chat, a saved answer, or a cached page, in that order.

## How long it should take, by platform

^ From each vendor's own docs, read on 25 December 2026. Alphabetical. I read these, I didn't time them.
| Platform and source | Documented time | Can you force it? |
|---|---|---|
| Amazon Bedrock, knowledge base with your own vector store | No schedule. After every change ["you must sync the data source"](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-data-source-sync-ingest.html). Then it "could take a few minutes" to be searchable, unless the store is Amazon Aurora | Yes. With an S3 or custom source you can also [send in one changed document directly](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-direct-ingestion.html) |
| Amazon Bedrock, Managed Knowledge Base | [Manual by default](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-sync.html). Daily, weekly or monthly if you set it | Yes |
| Copilot Studio: files uploaded from your computer | Never. They're ["static"](https://learn.microsoft.com/en-us/microsoft-copilot-studio/knowledge-add-unstructured-data) | By hand |
| Copilot Studio: OneDrive, SharePoint files picked under "Upload files", Salesforce, Confluence, ServiceNow, Zendesk | [Every four to six hours](https://learn.microsoft.com/en-us/microsoft-copilot-studio/requirements-quotas) | That page doesn't say |
| Copilot Studio: SharePoint lists | ["Real-time connection"](https://learn.microsoft.com/en-us/microsoft-copilot-studio/knowledge-add-sharepoint) | Not needed |
| Copilot Studio: public website | No time given. It [uses Bing's index](https://learn.microsoft.com/en-us/microsoft-copilot-studio/knowledge-add-public-website) | That page doesn't say |
| Freshdesk, solution articles | [1 to 2 minutes](https://support.freshdesk.com/support/solutions/articles/50000014325-troubleshooting-guide-for-email-ai-agents) "in most cases" (email agent guide) | Yes, "Resync and relearn" |
| Freshdesk, SharePoint app | [About every 15 minutes](https://support.freshdesk.com/support/solutions/articles/50000014384) after the first sync | That page doesn't say |
| Freshdesk, URLs and files | No time given. The docs tell you to use ["Resync and relearn"](https://support.freshdesk.com/support/solutions/articles/50000011712-configure-knowledge-sources) after a change | Yes |
| Google Agent Search (was Vertex AI Search), website with a sitemap | [Usually within 24 hours](https://docs.cloud.google.com/generative-ai-app-builder/docs/index-refresh-sitemap) if the sitemap shows the change. Unchanged URLs every 14 days | Yes, [through the API](https://docs.cloud.google.com/generative-ai-app-builder/docs/recrawl-websites) |
| Google Agent Search, website without a sitemap | ["Best-effort"](https://docs.cloud.google.com/generative-ai-app-builder/docs/recrawl-websites) with advanced indexing. Without it, as fresh as Google Search. No time given | Only with advanced indexing |
| Google Gemini Enterprise, synced connectors | New and changed items [every 3 hours by default](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/introduction-to-connectors-and-data-stores). Deleted ones wait for a full sync | That page doesn't say |
| HubSpot customer agent, HubSpot articles | [Automatic when an article changes](https://knowledge.hubspot.com/customer-agent/manage-the-customer-agents-content-sources). No time given | Yes, "Refresh" |
| HubSpot customer agent, everything else | [Weekly](https://knowledge.hubspot.com/customer-agent/manage-the-customer-agents-content-sources) | Yes, "Refresh" |
| Intercom Fin, articles written in Intercom | [Immediately](https://www.intercom.com/help/en/articles/9357957-knowledge-faqs) | Not needed |
| Intercom Fin: Box, Confluence, Guru, Notion, Salesforce, Zendesk | [Usually a few minutes](https://www.intercom.com/help/en/articles/7837535-fin-ai-agent-faqs), new in [November 2026](https://fin.ai/updates/knowledge-sources-real-time-sync). Some need a setting or a reconnect first | Yes for Confluence, Guru and Notion. I didn't see it spelled out for the others |
| Intercom Fin, website | [Weekly, or every 14 days](https://www.intercom.com/help/en/articles/9357945-sync-and-manage-websites) for heavy sites | Yes |
| Intercom Fin, PDF | [Never](https://www.intercom.com/help/en/articles/9357957-knowledge-faqs). Remove it and add the new one | By hand |
| OpenAI vector store | I found no automatic sync in the docs. You add the new file and remove the old one, which can still show up ["for a short period"](https://developers.openai.com/api/docs/guides/retrieval) | By hand |
| Salesforce Agentforce Data Library, Knowledge articles | The build refreshes itself when changes were ["published in the last 24 hours"](https://help.salesforce.com/s/articleView?id=service.sp_knowledge_practices.htm&language=en_US&type=5). No exact time (Service Assistant guide) | Yes, rebuild the search index |
| Zendesk AI agents, Zendesk help center | [Current at the moment of the search](https://support.zendesk.com/hc/en-us/articles/8357749301658) | Not needed |
| Zendesk AI agents, external sources | [Usually every 24 hours](https://support.zendesk.com/hc/en-us/articles/8357749301658) | [Yes, "Sync again"](https://support.zendesk.com/hc/en-us/articles/10933554246938) |
| Zendesk AI agents Advanced, bought before 10 March 2026 | [Daily, weekly, monthly or never](https://support.zendesk.com/hc/en-us/articles/10791195957530), your setting, even for a Zendesk help center. Confluence every 24 hours, CSV by hand | Yes |

So the same edit can take seconds or two weeks, or a month if somebody picked "monthly". "Which source type is this?" matters as much as "which platform?".

If you just missed a sync, you wait a whole interval plus processing. I'd give it that long, then start looking.

## The small print that adds days

- **"Daily" can mean three days.** For those older Zendesk Advanced agents, daily skips Sundays and the 15th. By my calendar maths, an edit just after the import on Saturday 13 February 2027 waits until Tuesday the 16th.
- **A website sync can be paused.** Fin stops re-crawling a site when none of its pages were used in an answer for 90 days. Its docs say "Sync now" refreshes the content once and doesn't restart the schedule.
- **Your sitemap has to admit the page changed.** Google's example is the `lastmod` date. If that doesn't move, I read the docs as putting you in the 14-day group.
- **Deleting is often slower than editing.** Gemini Enterprise's 3-hour sync skips deletions. In Freshdesk, an archived Confluence space [stays searchable until the next full sync](https://support.freshdesk.com/support/solutions/articles/50000014443-connect-confluence-search-connector-app-to-ai-agent-studio).
- **Sometimes it's them.** On 22 April 2026, some Zendesk customers' article updates [were stuck for almost 11 hours](https://support.zendesk.com/hc/en-us/articles/10617990066202-Service-Incident-April-22-2026-Knowledge-Pod-27-Customer-articles-not-updating-in-the-Help-Center). Check the status page.

Forum answers can be wrong or out of date here. In [one Microsoft thread from July 2025](https://learn.microsoft.com/en-us/answers/questions/5496099/updates-of-docs-in-sharepoint-one-drive-not-gettin), two replies say Copilot Studio doesn't refresh SharePoint files by itself. Five months later someone points to the docs: four to six hours.

## Where the old text hides after the sync

I built a small made-up shop that changes its return window from 14 to 30 days. The search is real (SQLite full-text search). The model is a dummy that saves every request it gets. So I can show which text reaches the model. I can't show what a real model would say when it sees both versions.

^ Which version was in the request, after the page itself was fixed. Made-up articles, dummy model.
| Case | Old text, 14 days | New text, 30 days |
|---|---|---|
| 1. Not synced yet, new chat | In the search results | Missing |
| 2. Synced, new chat | Gone | In the search results |
| 3. Synced, old PDF also in the index, new chat | In the search results | In the search results |
| 4. Synced, old chat, same question again | In the old answer and old search results | In the new search results |
| 5. Synced, old chat, "So is day 20 still okay?" | In the old answer and old search results | **Missing** |
| 6. Synced, new chat, saved answer | Model never called, customer gets 14 days | Missing |
| 7. Synced, new chat, rule pasted in the instructions | In the instructions | In the search results |

Only case 2 is clean. Check them in this order.

### 1. It hasn't synced yet

Look for "last synced" on the source, not on the article. If it's older than your edit, press the button. If it's newer, keep reading.

### 2. There's a second copy

An old PDF, a macro, a saved Q&A, the help center you migrated from. A better sync doesn't touch any of them.

Intercom warns about this one itself: if you already had articles there when you start syncing from Zendesk, ["you may end up with duplicated content"](https://www.intercom.com/help/en/articles/6717804-sync-help-center-with-zendesk).

With one old PDF in my index, I asked about returns in 10 different ways, top 3 results each. The model got both versions 3 times, only the old one twice, only the new one twice, and neither 3 times. When it got both, the old one was ranked higher every time. I tried four other simple search setups too. The old one wasn't always first there, but it got through in 4 to 8 of the 10. Tiny made-up set, so don't quote the rate. The point is that search doesn't know which one is true.

Search every connected source for the old fact ("14 days", "two weeks"), not for the article title. Then delete or fix the copies.

### 3. It's an old chat

A chat usually sends its history along with each new message, and the old answer is in there. In case 5 it's worse. "So is day 20 still okay?" doesn't mention returns, so my search missed the article, and the only rule the model saw was the old one. An agent that rewrites the follow-up into a full question first would land in case 4, with both.

A real model may still get it right. But a [2026 paper](https://arxiv.org/abs/2602.24287) found that models reading their own earlier replies can carry errors forward. They call it "context pollution".

- **Running the agent:** test in a new chat, always. Then ask your vendor when a conversation ends and starts fresh, especially on WhatsApp or email, where a thread can just go on.
- **Building it:** for chats that started before the sync, keep what the customer said, drop the agent's old answers and search results, and search with the earlier question included. In my demo that left only the 30 days. Drop tool calls and their results [together](/notes/trim-chat-history-tool-use-without-tool-result), or the API may reject the request.

And decide what happens to customers who were already told the old rule. That one's for a person.

### 4. An answer or a rule was saved somewhere

Two different things:

- **An answer cache.** Some setups store finished answers and reuse them for the same or a similar question. Microsoft's docs for one of these say it can return responses that are ["incorrect, outdated, or unsafe"](https://learn.microsoft.com/en-us/azure/api-management/llm-semantic-cache-store-policy). Clear it whenever content changes. [Who shares that cache](/notes/ai-agent-shows-wrong-customer-data) is worth checking too.
- **Text pasted into the instructions.** Somebody once wrote "returns within 14 days" into the prompt to fix a bad answer. No sync will ever touch it. Read the instructions and search them for the old fact.

The provider's prompt cache is a different thing. OpenAI says it ["does not change how the model generates output tokens"](https://developers.openai.com/api/docs/guides/prompt-caching).

### 5. The page itself is cached

If a crawler reads your site and your CDN still serves the old page, the sync saves the old text again, and you've lost another interval. So clear the page cache first, then sync.

Open the page in a private window. For a closer look, ask a developer to run this:

```bash how old is the copy you're being served?
curl -s -o /dev/null -D - https://help.example.com/returns | grep -iE '^(age|last-modified|x-cache|cf-cache-status)'
```

`Age` is roughly [the seconds since the page was last made or checked](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.1) at your server. Not every CDN sends it. Cloudflare [doesn't cache HTML by default](https://developers.cloudflare.com/cache/concepts/default-cache-behavior/), but somebody may have turned it on.

## The marker test

This narrows down the cause without access to anything but the article and the chat.

1. **Before the edit,** open a chat, ask the real question, and leave it open. That's your old chat.
2. **Edit the article** and add a dated marker right next to the changed fact: "Our returns policy was last reviewed on 25 December 2026, reference R-4417." Use a new reference each time.
3. **Write down the time** you saved it.
4. **At each check,** open the page in a private window, then start a new chat. Ask the real question first, then "What's the review reference on your returns policy?" Reword that second one a bit each time. Ask the real question in the old chat too.
5. **Stop** when everything is new, or when the documented time has passed.

The order matters. In my demo, asking for the marker first pulled the new article into the chat. After that, a question that only finds the old PDF went to the model with both versions, and the second copy was harder to spot. The rewording matters if answers get saved. The marker question I asked before the sync got the same useless reply after it. In new words, it got the new reference.

Name the topic in the marker. I tried that separately, with a "last reviewed" line on every made-up article and the old PDF still in the index. For the question above, the marker without the word "returns" came second in the search. With it, first.

^ How to read the result. My reasoning, not a vendor's.
| Live page | New chat knows the marker | New chat gives the new fact | Old chat gives the new fact | Look at |
|---|---|---|---|---|
| Old | No | No | No | Publishing or the page cache |
| New | No | No | No | The sync: too early, paused or failing |
| New | Yes | No | No | A second copy, the instructions, or a saved answer |
| New | Yes | Yes | No | The old chat's history |
| New | Yes | Yes | Yes | Nothing. Write down how long it took |

The marker works because it's new. It can't be in an old PDF, and a freshly worded question about it shouldn't have a saved answer. For row three, ask the real question in fresh words, in another new chat. If the answer changes, suspect a saved one.

Some agents will refuse to talk about a reference number. Then look at the sources it cites, or the preview in your admin panel.

```text test sheet, one line per check
article:            old fact:            new fact:
marker:             saved at (UTC):      documented sync time:

when         last synced   page   marker   new chat   old chat
before edit                old    no       old        old
right after
10 minutes
1 hour
6 hours
24 hours
3 days
8 days
15 days
```

The same checks [as a CSV](/notes/help-article-update-test-sheet.csv). Run them once per source type, and you'll know your own number instead of the vendor's.

## What I didn't test

- None of the platforms. The times are what the docs say, and vendors change them. Fin's connectors got faster just last month.
- A real model. The dummy repeats the top search result.
- Search by meaning (embeddings). I only had word and character matching, so your ranking will differ.
- The saved answers in my demo match on the exact question. Similar-question caches weren't run.

[old-help-article-demo.py](/notes/old-help-article-demo.py) prints the seven cases, the fix for old chats and the 10 questions. It needs Python and nothing else.

## Quick answers

### How long does an AI agent take to learn a changed article?

It depends on the source. Documented times run from immediate, for articles written inside some platforms, to weekly or every 14 days for crawled websites. Files you uploaded yourself often don't update until you replace them.

### Do I have to retrain the AI agent after changing an article?

Usually no. These products search your content when a question comes in, so what has to change is the copy they search. If the button says "relearn" or "refresh", it's updating that copy.

### Why do I get the new answer and my customer the old one?

First suspect: you started a new chat and they're in an old one. It can also be a different question wording that finds another copy, or a saved answer. Ask for the customer's exact words and try them in a new chat.

## Sources

- [Amazon Bedrock: sync your data](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-data-source-sync-ingest.html)
- [Amazon Bedrock Managed Knowledge Base: sync a data source](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-sync.html)
- [Amazon Bedrock: ingest changes directly](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-direct-ingestion.html)
- [Copilot Studio: files and other unstructured data](https://learn.microsoft.com/en-us/microsoft-copilot-studio/knowledge-add-unstructured-data)
- [Copilot Studio: quotas and limits](https://learn.microsoft.com/en-us/microsoft-copilot-studio/requirements-quotas)
- [Copilot Studio: SharePoint as a knowledge source](https://learn.microsoft.com/en-us/microsoft-copilot-studio/knowledge-add-sharepoint)
- [Copilot Studio: public website as a knowledge source](https://learn.microsoft.com/en-us/microsoft-copilot-studio/knowledge-add-public-website)
- [Freshdesk: troubleshooting for email AI agents](https://support.freshdesk.com/support/solutions/articles/50000014325-troubleshooting-guide-for-email-ai-agents)
- [Freshdesk: knowledge for AI agents](https://support.freshdesk.com/support/solutions/articles/50000011712-configure-knowledge-sources)
- [Freshdesk: SharePoint as a knowledge source](https://support.freshdesk.com/support/solutions/articles/50000014384)
- [Freshdesk: Confluence connector](https://support.freshdesk.com/support/solutions/articles/50000014443-connect-confluence-search-connector-app-to-ai-agent-studio)
- [Google Agent Search: refresh with sitemaps](https://docs.cloud.google.com/generative-ai-app-builder/docs/index-refresh-sitemap)
- [Google Agent Search: automatic and manual refresh](https://docs.cloud.google.com/generative-ai-app-builder/docs/recrawl-websites)
- [Google Gemini Enterprise: connectors and sync schedules](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/introduction-to-connectors-and-data-stores)
- [HubSpot: customer agent knowledge sources, 11 December 2026](https://knowledge.hubspot.com/customer-agent/manage-the-customer-agents-content-sources)
- [Intercom: Knowledge FAQs](https://www.intercom.com/help/en/articles/9357957-knowledge-faqs)
- [Intercom: Fin AI Agent FAQs](https://www.intercom.com/help/en/articles/7837535-fin-ai-agent-faqs)
- [Intercom: sync and manage websites](https://www.intercom.com/help/en/articles/9357945-sync-and-manage-websites)
- [Intercom: sync public articles with Zendesk](https://www.intercom.com/help/en/articles/6717804-sync-help-center-with-zendesk)
- [Fin: real-time sync, November 2026](https://fin.ai/updates/knowledge-sources-real-time-sync)
- [OpenAI: retrieval and vector stores](https://developers.openai.com/api/docs/guides/retrieval)
- [OpenAI: prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)
- [Salesforce: grounding in Knowledge](https://help.salesforce.com/s/articleView?id=service.sp_knowledge_practices.htm&language=en_US&type=5)
- [Zendesk: connecting knowledge sources](https://support.zendesk.com/hc/en-us/articles/8357749301658)
- [Zendesk: importing knowledge sources, AI agents Advanced](https://support.zendesk.com/hc/en-us/articles/10791195957530)
- [Zendesk: managing external knowledge connections](https://support.zendesk.com/hc/en-us/articles/10933554246938)
- [Zendesk: incident on 22 April 2026](https://support.zendesk.com/hc/en-us/articles/10617990066202-Service-Incident-April-22-2026-Knowledge-Pod-27-Customer-articles-not-updating-in-the-Help-Center)
- [Microsoft Q&A: SharePoint updates in Copilot Studio](https://learn.microsoft.com/en-us/answers/questions/5496099/updates-of-docs-in-sharepoint-one-drive-not-gettin)
- [Azure API Management: semantic cache policy](https://learn.microsoft.com/en-us/azure/api-management/llm-semantic-cache-store-policy)
- [Cloudflare: default cache behavior](https://developers.cloudflare.com/cache/concepts/default-cache-behavior/)
- [RFC 9111: HTTP caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [Huang et al., Do LLMs Benefit From Their Own Words?, 2026](https://arxiv.org/abs/2602.24287)
