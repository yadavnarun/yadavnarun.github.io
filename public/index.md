# Narun Yadav: AI agents, voice bots and automations that run in production

Narun Yadav is an AI consultant and engineer. As founding engineer at Rifa he built voice AI agents handling 100K+ calls a month for debt collection, and as founding engineer at Floworks (YC W23) he built a function calling engine (arXiv 2410.17950), a WhatsApp platform and autonomous cold email and LinkedIn outreach agents. He helps startups and businesses plan, build and integrate AI agents, automations, MVPs and PCI/SOC2-ready infrastructure.

## Services

- [AI Automation for Businesses](https://narun.in/services/ai-automation): Turn the repetitive work your team does every week into agents and workflows that run on their own.
- [Voice AI Agents](https://narun.in/services/voice-ai-agents): Inbound and outbound voice agents with low latency, real telephony and compliance built in.
- [AI Sales Outreach Agents](https://narun.in/services/ai-sales-outreach-agents): Cold email and LinkedIn agents that enrich leads, personalise, follow up and book meetings.
- [WhatsApp & Telegram AI Bots](https://narun.in/services/whatsapp-telegram-bots): Chat agents on the apps your customers already use, with tool calling into your systems.
- [LLM Application Development](https://narun.in/services/llm-application-development): Tool calling, RAG over your documents and model evals, built to work with real users.
- [MVP Development](https://narun.in/services/mvp-development): 6 to 8 weeks from idea to a deployed product, on a stack that scales.
- [PCI DSS & SOC2 Engineering](https://narun.in/services/pci-dss-soc2-compliance): The engineering work behind PCI DSS and SOC2, so compliance stops blocking enterprise deals.
- [Architecture & Infrastructure Review](https://narun.in/services/architecture-review): An outside review of what breaks at scale, and a plan to fix it.
- [AI for Debt Collection](https://narun.in/industries/debt-collection-ai): Voice and chat agents for collections, built and run at 100K+ calls a month.

## Case studies

- [Rifa: voice AI for debt collection at 100K+ calls a month](https://narun.in/work/rifa-voice-ai)
- [Floworks (YC W23): function calling engine, WhatsApp platform and outreach agents](https://narun.in/work/floworks-function-calling)

## Notes

- [One agent fixes the ticket, another one tries to prove it wrong](https://narun.in/notes/ticket-to-pr-agents): One agent fixes the ticket, a second one attacks the fix. What that catches, what gets past it, and what the 2026 papers say about AI reviewing AI.
- [25 clean runs can hide a bug that hits 1 call in 10](https://narun.in/notes/how-many-eval-runs): A bug that hits 3% of calls sails through 25 clean runs almost half the time. The maths, a small script, and when to stop.
- [I broke a toy agent eleven ways and the tests stayed green](https://narun.in/notes/agent-tests-that-pass-without-testing): Eleven broken agents, one green test suite. The checks that turned them all red, and what got through when I removed them one by one.
- [The failover worked, and lost every tool call](https://narun.in/notes/llm-failover-lost-tool-calls): The backup model answered, the text read fine, and every tool call was gone. One made-up deployment name was enough.
- [Your voice agent's latency dashboard starts the clock too late](https://narun.in/notes/voice-agent-latency-wrong-span): Same calls, two stopwatches: the dashboard says 585 ms, the caller waited 877. Where the clock starts, and how to catch it.
- [Name the function that froze your asyncio event loop](https://narun.in/notes/asyncio-event-loop-blocked): How to get the name of the function blocking asyncio, why a thread often doesn't fix it, and why another process sometimes doesn't either.
- [My search needed a 570 MB model to say "nothing found". Then I tested that](https://narun.in/notes/search-that-says-nothing): I gave my search a 570 MB model just to say "nothing found". On fresh queries, one plain number did about as well.
- [Ten coding agents, one laptop, one lock](https://narun.in/notes/coding-agents-one-laptop): Around ten coding agents share one Mac. My lock grew to nine rules, then I found the operating system already had three of them.
- [The render took most of an hour. The renderer needed seconds](https://narun.in/notes/blender-python-slow-bmesh): A 3D still took most of an hour. The renderer needed seconds. The rest was a Python loop that got four times slower each time the scene doubled.
- [My extractor scored 90%. On documents it had never seen, about half](https://narun.in/notes/extraction-accuracy-fresh-samples): On my test set the new extractor crushed the old one. On files neither had seen, they tied. How test sets wear out.
- [How to pick test cases for an AI agent from real conversations](https://narun.in/notes/ai-agent-test-cases): Random picks against HDBSCAN and k-means on 10,042 public chats. Grouping covers more topics. It's the wrong tool for measuring a failure rate.
- [How an AI voice agent takes card payments without the LLM getting the card number](https://narun.in/notes/ai-voice-agent-card-payments): Keep the card number away from the model, the transcript and the recording. The flow, the PCI rules and a leak checker.
- [AI debt collection calls: the US and India rules your agent has to follow](https://narun.in/notes/ai-debt-collection-call-rules): Call hours, call limits, consent, recording and caller ID for AI collections calls in the US and India, from the official texts.
- [14 questions to ask an AI consultant before you hire one](https://narun.in/notes/questions-to-ask-ai-consultant): 14 questions, what a good answer sounds like, when to walk away, and how I'd answer each one myself.
- [Your LLM call can hang for 30 minutes, or forever, on default settings](https://narun.in/notes/llm-sdk-default-timeouts-retries): What each LLM SDK really does when the API hangs or fails. Some wait 30 minutes, some wait forever, and a ping every second gets past most of them.
- [Your LLM stream got cut off and nothing raised an error](https://narun.in/notes/llm-stream-cut-off-no-error): I cut LLM streams in the middle of a tool call and wrote down which SDK calls raise, which stay quiet, and which agent loop refunds 12 instead of 1250.
- [MCP tool timeouts: the default per client, and what keeps running after](https://narun.in/notes/mcp-tool-timeout): The default tool-call timeout in each MCP client and SDK, what progress does to it, and what your tool keeps doing after the client has left.
- [Why Python search libraries break Hindi text, and one fix for each](https://narun.in/notes/hindi-text-breaks-python-search-libraries): Default tokenizers in scikit-learn, bm25s, SQLite and rouge_score cut Hindi words at every vowel sign or drop them. What breaks, and the one setting that fixes each.
- [json.dumps makes non-English tool results up to 7x bigger](https://narun.in/notes/json-dumps-unicode-tool-result-tokens): Python's json.dumps turns non-English text into escape codes, and the model pays for every one. Measured in 21 languages, with the framework code paths that still do it.
- [Voice agent call drops after exactly 15, 30, 32 or 60 seconds: find the timer](https://narun.in/notes/voice-agent-call-drops-after-exact-seconds): A lookup table from the second a voice call dropped to the timer that probably did it, each row read in a spec, a docs page or source code.
- [What date does "next Friday" become? I asked six date parsers](https://narun.in/notes/next-friday-date-parser-test): Six date parsers, 53 things callers say, every day of the week. Where they disagree for good reasons, where they're wrong, and what to read back.
- [Your voice agent's phone audio sounds wrong. Which bug is it?](https://narun.in/notes/phone-audio-sounds-wrong-voice-agent): Static, pops, chipmunk, slow, clicks, drift, harsh. What each one says about the bytes, and a script that tells you what format they really are.
- [AI voice calls in India: what TRAI's A2P declaration rule actually says](https://narun.in/notes/ai-voice-calls-india-trai-a2p-declaration): Outbound AI calls in India have to be declared to your telecom operator first. The clauses, the dates, and the ten-day gap in the Gazette.
- [Do people really reply within 200 milliseconds? Where voice AI's latency numbers come from](https://narun.in/notes/200ms-human-response-time-voice-ai-source): The 200, 300, 500 and 800 ms claims in voice AI, traced to the paper, the sample and the statistic. Plus one sentence you can safely copy.
- [You rolled back the voice agent. Who is still talking to the bad one?](https://narun.in/notes/voice-agent-rollback-calls-in-progress): A rollback protects the next caller. The ones already on the line are a separate job. What eight platforms document, and a one-page runbook.
- [Taking over an AI agent from an agency or freelancer: what you can transfer and what you rebuild](https://narun.in/notes/ai-agent-handover-what-can-be-transferred): Which accounts, numbers and workflows really move when you take over an AI agent, which you rebuild, and a sheet to fill in.
- [Repairing cut-off JSON gives you valid JSON with wrong values](https://narun.in/notes/json-repair-truncated-output-wrong-values): I cut JSON after every character and gave the pieces to five repair and partial-JSON libraries. A half-written 12500 comes back as 125, and nothing complains.
- [Turning "oh double seven" into a phone number, in English and Hindi](https://narun.in/notes/parse-spoken-phone-number-double-triple-hindi): One Python file that reads "oh double seven" and "शून्य डबल सात" out of a transcript, and asks again when it can't be sure. With 96 test phrases as a CSV.
- [Your voice agent pauses mid-sentence because of a full stop](https://narun.in/notes/voice-agent-sentence-splitter-test): I fed 72 phone replies to the sentence splitters in LiveKit, OpenAI's voice SDK and Pipecat, token by token, and counted every cut in the wrong place.
- [Why your Pydantic dict field always comes back empty](https://narun.in/notes/pydantic-dict-field-empty-structured-output): One Pydantic model, six Python libraries, and the schema each one really sends. In some of them a dict field can only be {}.
- [How long each voice stack waits before it decides you're done talking](https://narun.in/notes/voice-agent-end-of-turn-defaults): How long LiveKit, Pipecat, OpenAI Realtime, Deepgram, Vapi and others wait by default before they decide the caller is done. Read from source, with the waits that add up kept apart from the ones that don't.
- [AI voice agent uptime: what the vendors commit to in writing, and what you can promise](https://narun.in/notes/ai-voice-agent-uptime-sla-what-vendors-commit-to): What 23 LLM, speech, phone and agent platform services put in writing about uptime, and what that adds up to for one phone call.
- [20 customer service AI statistics, traced to the original](https://narun.in/notes/customer-service-ai-statistics-checked): I traced 20 popular chatbot and customer service AI numbers to their original documents. Two were measured. Half are forecasts, and most of the ones now due can't be checked.
- [What counts as "resolved"? Same conversations, eight different rates](https://narun.in/notes/what-counts-as-resolved-ai-agent-same-logs): One made-up log of 1,000 conversations, scored with six vendors' published rules. The rate went from 37.5% to 68.8% and only the wording changed.
- [What LangGraph's RetryPolicy retries by default, and when your tool runs twice](https://narun.in/notes/langgraph-retry-policy-default-errors-tool-runs-twice): Which errors LangGraph's RetryPolicy retries depends on your HTTP client. I ran 50 real errors through it and counted the double orders.
- ["Server-sent event exceeded the 1048576 byte limit" with a 600 KB MCP result](https://narun.in/notes/mcp-tool-result-too-large-1048576-byte-limit): Why a 600 KB MCP tool result breaks a 1 MiB limit, why the same tool only fails sometimes, and how to get big results through.
- ["Failed to detach context" when you stream from an LLM: harmless or not?](https://narun.in/notes/opentelemetry-failed-to-detach-context-llm-streaming): What "Failed to detach context" means when you stream from an LLM, when you can ignore it, and when it files your next spans under a stream you already dropped.
- [How to trim chat history without breaking tool calls](https://narun.in/notes/trim-chat-history-tool-use-without-tool-result): I ran every window size through eight history trimmers. Some send a tool result without its call, one hides half of a parallel call, and the usual fix can hand you an empty list.
- [Why RAG nDCG goes above 1: chunks that repeat the document id](https://narun.in/notes/rag-ndcg-above-1-duplicate-chunks): Three chunks from one correct document can score 2.13 out of 1. I put the same rankings through eight formulas to see which mistake gives which number.
- [Your agent's approval list, and the tools that aren't on it](https://narun.in/notes/agent-tool-approval-unlisted-tools-run): Three agent SDKs, one fake shop server, and what happens to a tool you forgot to list, misspelled, or got from the MCP server a minute ago.
- [Why your voice agent stops hearing the caller mid-call, with no error](https://narun.in/notes/voice-agent-stops-hearing-caller-silent-websocket): How long each WebSocket client takes to notice that speech-to-text stopped answering, and the two checks that catch it.
- [Do Pydantic limits like gt, le and pattern reach the model?](https://narun.in/notes/pydantic-field-constraints-structured-output-by-sdk): gt, le, pattern, max_length and friends through eight Python libraries. Some send them, some turn them into text, one refuses and one drops them.
- [Your agent's tool raised an error. Does the run die, and what does the model see?](https://narun.in/notes/agent-tool-raises-exception-crash-or-message): I broke one tool call in six ways across eight agent setups and saved the exact text the model got. When the tool crashed, two of them handed it the made-up database password.
- [How many past tickets should you read before you scope an AI agent?](https://narun.in/notes/how-many-past-tickets-to-scope-ai-agent): 300 random tickets covered about 92% of the volume on two public datasets. One busy week of city requests did much worse, and looked finished anyway.
- [How long should your bot wait when people send five messages in a row?](https://narun.in/notes/whatsapp-bot-wait-time-multiple-messages): People send one thought in three messages. I measured what each second of waiting buys on three public chat logs, and the popular 3 seconds buys very little.
- [Do AI agent traces store customer conversations by default, and where do they go?](https://narun.in/notes/ai-agent-traces-customer-data-default-settings): Which agent libraries send customer messages and tool data out in their traces by default, where they send them, and the exact setting that stops it.
- [Do you legally have to let customers reach a human instead of your AI agent?](https://narun.in/notes/legal-right-to-human-instead-of-ai-agent): Which laws say a customer must be able to reach a person instead of your AI agent, who is too small to be covered, and a script that checks your bot's transcripts.
- [How many AI agent conversations should a person review each week?](https://narun.in/notes/how-many-ai-agent-conversations-to-review-each-week): About 75 random conversations a week, plus the flagged ones. Why a percentage is the wrong unit, and what happens when your reviewer misses things.
- [Zero data retention: which AI agent features still store customer data?](https://narun.in/notes/zero-data-retention-features-that-still-store-data): Which AI agent features keep customer data even with zero data retention, by provider, with the sentence in the docs that decides it and the setting to change.
- [Does input_tokens include cached tokens? Depends on who hands it to you](https://narun.in/notes/input-tokens-include-cached-tokens-by-sdk): I sent the same made-up Claude answer through the raw SDK and the big frameworks. The SDK says 1,000 input tokens, most of the others say 9,500, and both are right.
- [AI takes 60% of the calls. How many people do you still need?](https://narun.in/notes/how-many-human-agents-after-ai-takes-calls): If AI finishes 60% of the calls, how many people do the rest need? A grid, the break-even, and a simulation of the messy parts.
- [Why your voice agent skips words or reads symbols aloud](https://narun.in/notes/voice-agent-tts-text-filter-removes-words): I ran 49 phone replies through the text filters that sit in front of the TTS. Some words vanish, some symbols survive, and the transcript shows neither.
- [What pass mark should go in an AI agent contract?](https://narun.in/notes/ai-agent-acceptance-criteria-pass-mark-contract): A pass mark of 95 out of 100 lets an 8% failure agent through 18% of the time and fails a true 95% agent 38% of the time. Better numbers, a calculator and clause wording.
- [Why your AI agent changes the last digits of a long ID](https://narun.in/notes/ai-agent-tool-call-long-id-last-digits-wrong): I sent a 19-digit ID through eleven Python and Node agent SDKs and a pile of JSON parsers. Every Python SDK kept it. JavaScript and protobuf didn't, and nothing raised an error.
- [How long should a new AI agent stay on 5% of your calls?](https://narun.in/notes/ai-agent-rollout-how-long-at-5-percent): Two weeks at 5% is 700 conversations for one company and 35 for another. How to turn days into conversations, with tables, a stop rule and a calculator.
- [Can you hide customer data from the AI, and what still gets through?](https://narun.in/notes/mask-customer-data-before-llm-what-gets-through): I put made-up customers through LangChain's and LiteLLM's maskers and read what the model received. Which places and formats got through, what masking breaks, and a leak checker for your own agent.
- [Pydantic serializer warnings: did you lose data?](https://narun.in/notes/pydantic-serializer-warnings-unexpected-value-data-lost): What the Pydantic serializer warning means, whether your data is gone, and the dumps that lose data without any warning.
- [What stops an AI agent from looping forever? The default limits, tested](https://narun.in/notes/ai-agent-infinite-loop-default-step-limits): I gave ten agent loops a fake model that asks for the same tool for ever. Some stopped after 5 model calls, one had no limit at all, and two voice agents handing over to each other never stopped.
- [Are the last four digits enough for an AI phone agent to find the right customer?](https://narun.in/notes/ai-phone-agent-last-four-digits-identify-caller): How often two customers share the same last four digits or birth date, by customer count. Plus a script that counts the clashes in your own customer list without showing any of it.
- [How many calls at once should your AI phone agent handle? Average plus 20% isn't enough for a small line](https://narun.in/notes/ai-phone-agent-how-many-simultaneous-calls-buffer): Common advice is your average plus 20%. At 5 calls at once that turns away 19% of callers. The table, the real number, and a script for your own call log.
- ["Input should be a valid list", but the model did send a list](https://narun.in/notes/mcp-input-should-be-a-valid-list-json-string): The model sent a list, your tool got the text of a list. I sent the same bad arguments to nine Python and three Node setups. One repairs them, and that repair has traps of its own.
- [MCP "Attempted to exit cancel scope in a different task": what causes it and what fixes it](https://narun.in/notes/mcp-attempted-to-exit-cancel-scope-different-task): Why closing an MCP client raises "Attempted to exit cancel scope in a different task", why the same mistake sometimes hangs with no error, and a small class that fixes both.
- [A customer asks you to delete their data. What does your AI agent still keep?](https://narun.in/notes/delete-customer-data-from-ai-agent-what-stays): I hid a marker word in a chat, deleted the chat with each library's own method, and searched for the word again. It survived most of them.
- [Can your AI agent show one customer another customer's data?](https://narun.in/notes/ai-agent-shows-wrong-customer-data): A fake model asked five agent setups for somebody else's orders. What the tools received, five routes that need no bad model, and five questions for your builder.
- [Your AI agent books the wrong hour. The size of the error tells you why](https://narun.in/notes/ai-booking-agent-wrong-hour-timezone-clock-change): How far off the booking is tells you what broke. Nine payloads that cause it, how many bookings a clock change ruins, and a checker to run before launch.
- [Event loop is closed on every second LLM call, but the request was usually sent](https://narun.in/notes/event-loop-is-closed-asyncopenai-asyncanthropic-second-call): One async LLM client, several asyncio.run calls, and a server that counts. OpenAI fails every second call, Anthropic quietly sends almost every call twice.
- [How long do you have to keep AI agent call recordings, transcripts and logs?](https://narun.in/notes/how-long-to-keep-ai-agent-call-recordings-transcripts-logs): One table of keep-at-least and keep-no-longer rules for AI agent calls, transcripts and logs, quoted from the official texts. Plus a script that lists what is overdue.
- [If a person approves every AI answer, does it still save time, and how many mistakes get through?](https://narun.in/notes/human-checks-every-ai-answer-time-saved-mistakes-missed): Checking AI answers before they go out usually saves time on paper. The number to worry about is how many mistakes your checker waves through, and you can measure it.
- [If a user closes the chat, does the AI agent keep running?](https://narun.in/notes/user-closes-chat-does-ai-agent-keep-running): I hung up on 13 kinds of endpoint and three agent SDKs in the middle of a refund. Some finished with nobody watching. Some paid the money and never wrote it down.
- [Why Claude stops mid-sentence when you never set max_tokens](https://narun.in/notes/claude-reply-cut-off-default-max-tokens-by-framework): Claude needs a max_tokens on every request, so your framework picks one for you. I captured the number each library sends and what your code sees when Claude hits it.
- [What the model sees when your tool returns a datetime, None or an empty list](https://narun.in/notes/agent-tool-return-value-python-repr-instead-of-json): Return a datetime, a Pydantic model, None or an empty list from an agent tool, and the model may get Python code or nothing at all. I captured the exact text in four frameworks.
- [Can I let an AI agent draft emails but make it impossible to send them?](https://narun.in/notes/ai-agent-draft-emails-but-not-send-permissions): Which Gmail and Outlook permissions let an AI agent write drafts, which of them quietly allow sending too, and a small gateway that has no send route.
- [Can you cap how much money an AI agent can refund?](https://narun.in/notes/ai-agent-refund-limit-what-api-keys-can-restrict): What payment keys can limit, from six official docs, and a small tested gate for the part they can't: a daily total that holds when refunds come in parallel.
- [Why your AI agent blanks out fields nobody asked it to change](https://narun.in/notes/ai-agent-overwrites-fields-with-null-strict-mode-optional-arguments): You asked for a new email and the phone number vanished. I ran one tool through 22 Python and 6 Node setups, and tested five ways to write the update tool.
- [A person took over the chat. Why did the bot still reply?](https://narun.in/notes/bot-still-replies-after-human-takes-over-chat): A person took over the chat and the bot answered anyway. How often that happens, seven races I ran on my laptop, and a send guard that stops it as far as the channel allows.
- [If our AI agent gets worse overnight, how many days until the numbers show it?](https://narun.in/notes/ai-agent-got-worse-how-many-days-to-notice): Chats per day against size of the drop gives you days to an alert. Three alert rules with the same false alarm rate, what breaks them, and a script for your numbers.
- [We updated our help article. Why is the AI agent still giving the old answer?](https://narun.in/notes/ai-agent-still-gives-old-answer-after-help-article-update): Documented sync times from nine vendors, the five places an old help article hides, and a marker-sentence test that narrows down which one you have.
- [Does the model see the Args section of your tool's docstring?](https://narun.in/notes/tool-docstring-args-description-sent-to-model-by-framework): One tool, twelve ways to document it, eleven setups. I read the schema out of the real request to see where the parameter text lands, and which lines never get sent.
- [A customer replied CANCEL to an appointment text and now gets nothing from you](https://narun.in/notes/customer-replied-cancel-appointment-text-unsubscribed-opt-out-words): Why a customer who replies CANCEL to an appointment text stops getting your messages, which words do it on 15 services, and how they get back in.
- [If your AI agent changes the wrong records, can you undo it?](https://narun.in/notes/undo-ai-agent-changes-crm-records-restore-window): What 12 tools let you restore after a bad agent run, for how long, and a small tested undo journal for the changes they don't cover.
- [Why does our AI phone agent keep creating duplicate contacts in the CRM?](https://narun.in/notes/ai-phone-agent-duplicate-contacts-crm-phone-number-match): Why a phone agent keeps adding people you already have. What nine CRMs check on create, 2,000 test lookups across ten number formats, and a script that lists the duplicates in your export.
- [Your agent's tool returns a screenshot: does the model see an image, base64 text or nothing?](https://narun.in/notes/agent-tool-returns-image-base64-text-or-omitted-by-framework): Return a screenshot from an agent tool and the model may get an image, 213,000 tokens of base64, or a line saying the output was omitted. I read the outgoing request in six frameworks.
- [The person who connected our AI agent is leaving. What stops working when we turn off their account?](https://narun.in/notes/employee-leaves-ai-agent-automation-connections-stop-working): What stops and what quietly keeps running when you turn off the account of whoever connected your AI agent, for 15 tools, with an order for the last week.
- [Why AI misreads the small print on scanned invoices, and what scan DPI can fix](https://narun.in/notes/ai-misreads-small-print-scanned-invoice-dpi-after-resizing): Most AI APIs shrink a page before the model reads it. How many DPI survive on A4 and Letter, how tall small print ends up, and when cutting the page helps.
- [The vendor says 98% extraction accuracy. How many documents still need a person?](https://narun.in/notes/98-percent-field-accuracy-how-many-documents-need-review): With 20 fields at 98%, anywhere from 2 to 40 of every 100 documents contain a mistake. The exact range, seven measured systems, and the number to ask for instead.
- [Why LangChain's with_structured_output returns None with no error](https://narun.in/notes/langchain-with-structured-output-returns-none-no-error): LangChain's with_structured_output can hand you None and never say why. I sent eleven kinds of bad reply through nine setups to see which ones go quiet.

## FAQ

### I'm not a tech company. Can you still help?

Yes. If someone on your team does the same thing over and over (answering calls, chasing leads, copying data between tools, rebuilding the same report), it can probably be automated. Tell me the process and I'll tell you if it's worth it.

### How do you price?

Fixed price per milestone, agreed before I start. You know the full cost upfront, and nothing changes unless we both agree.

### Who owns the code?

You do. It lives in your repo and runs on your cloud. No lock-in to me or some platform I resell.

### Is it just you, or an agency?

Just me. The person on the first call is the person who builds and ships it. Nothing gets passed to a junior team.

### We already have developers. Can you work with them?

Yes. I can build alongside your team in your repo, or design the architecture and review their work. Everything's documented so they can run it after I'm done.

### Can you just advise, without building?

Yes. The architecture and infrastructure review is a fixed-scope look at what'll break as you grow, plus a written plan to fix it. Good first step if you're not sure what to build yet.

### What tools and models do you use?

Whatever fits the job and your budget: OpenAI, Anthropic, open-source models, your existing CRM and tools. When the choice matters I benchmark models instead of defaulting to the priciest one.

### What if you're not the right fit?

I'll say so on the first call, and point you to someone better if I know one.

---
Narun Yadav · mail@narun.in · Book a free 30-min call: https://l.narun.in/meet · https://narun.in
_Last updated 2026-12-23._
