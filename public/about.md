# About Narun Yadav

Narun Yadav is an AI consultant and engineer. As founding engineer at Rifa he built voice AI agents handling 100K+ calls a month for debt collection, and as founding engineer at Floworks (YC W23) he built a function calling engine (arXiv 2410.17950), a WhatsApp platform and autonomous cold email and LinkedIn outreach agents. He helps startups and businesses plan, build and integrate AI agents, automations, MVPs and PCI/SOC2-ready infrastructure.

## Notes

- [Ticket to pull request, with an auditor](https://narun.in/notes/ticket-to-pr-agents): One agent fixes the ticket, a second one attacks the fix. What that catches, what gets past it, and what the 2026 papers say about AI reviewing AI.
- [How many eval runs you need](https://narun.in/notes/how-many-eval-runs): A bug that hits 3% of calls sails through 25 clean runs almost half the time. The maths, a small script, and when to stop.
- [Agent tests that can't fail](https://narun.in/notes/agent-tests-that-pass-without-testing): Eleven broken agents, one green test suite. The checks that turned them all red, and what got through when I removed them one by one.
- [Failover that loses tool calls](https://narun.in/notes/llm-failover-lost-tool-calls): The backup model answered, the text read fine, and every tool call was gone. One made-up deployment name was enough.
- [Voice agent latency, measured right](https://narun.in/notes/voice-agent-latency-wrong-span): Same calls, two stopwatches: the dashboard says 585 ms, the caller waited 877. Where the clock starts, and how to catch it.
- [What froze my event loop](https://narun.in/notes/asyncio-event-loop-blocked): How to get the name of the function blocking asyncio, why a thread often doesn't fix it, and why another process sometimes doesn't either.
- [A search that can say nothing](https://narun.in/notes/search-that-says-nothing): I gave my search a 570 MB model just to say "nothing found". On fresh queries, one plain number did about as well.
- [Many coding agents, one laptop](https://narun.in/notes/coding-agents-one-laptop): Around ten coding agents share one Mac. My lock grew to nine rules, then I found the operating system already had three of them.
- [The renderer was never slow](https://narun.in/notes/blender-python-slow-bmesh): A 3D still took most of an hour. The renderer needed seconds. The rest was a Python loop that got four times slower each time the scene doubled.
- [90% on my test set, half on new files](https://narun.in/notes/extraction-accuracy-fresh-samples): On my test set the new extractor crushed the old one. On files neither had seen, they tied. How test sets wear out.
- [Picking AI agent test cases](https://narun.in/notes/ai-agent-test-cases): Random picks against HDBSCAN and k-means on 10,042 public chats. Grouping covers more topics. It's the wrong tool for measuring a failure rate.
- [Card payments with an AI voice agent](https://narun.in/notes/ai-voice-agent-card-payments): Keep the card number away from the model, the transcript and the recording. The flow, the PCI rules and a leak checker.
- [Rules for AI debt collection calls](https://narun.in/notes/ai-debt-collection-call-rules): Call hours, call limits, consent, recording and caller ID for AI collections calls in the US and India, from the official texts.
- [Questions to ask an AI consultant](https://narun.in/notes/questions-to-ask-ai-consultant): 14 questions, what a good answer sounds like, when to walk away, and how I'd answer each one myself.
- [LLM SDK timeouts and retries](https://narun.in/notes/llm-sdk-default-timeouts-retries): What each LLM SDK really does when the API hangs or fails. Some wait 30 minutes, some wait forever, and a ping every second gets past most of them.
- [The stream that stopped halfway](https://narun.in/notes/llm-stream-cut-off-no-error): I cut LLM streams in the middle of a tool call and wrote down which SDK calls raise, which stay quiet, and which agent loop refunds 12 instead of 1250.
- [MCP tool timeouts](https://narun.in/notes/mcp-tool-timeout): The default tool-call timeout in each MCP client and SDK, what progress does to it, and what your tool keeps doing after the client has left.
- [Search that shreds Hindi](https://narun.in/notes/hindi-text-breaks-python-search-libraries): Default tokenizers in scikit-learn, bm25s, SQLite and rouge_score cut Hindi words at every vowel sign or drop them. What breaks, and the one setting that fixes each.
- [Escaped tool results](https://narun.in/notes/json-dumps-unicode-tool-result-tokens): Python's json.dumps turns non-English text into escape codes, and the model pays for every one. Measured in 21 languages, with the framework code paths that still do it.
- [Which second did the call die?](https://narun.in/notes/voice-agent-call-drops-after-exact-seconds): A lookup table from the second a voice call dropped to the timer that probably did it, each row read in a spec, a docs page or source code.
- [What date is "next Friday"?](https://narun.in/notes/next-friday-date-parser-test): Six date parsers, 53 things callers say, every day of the week. Where they disagree for good reasons, where they're wrong, and what to read back.
- [Phone audio that sounds wrong](https://narun.in/notes/phone-audio-sounds-wrong-voice-agent): Static, pops, chipmunk, slow, clicks, drift, harsh. What each one says about the bytes, and a script that tells you what format they really are.
- [India's A2P rule for AI voice calls](https://narun.in/notes/ai-voice-calls-india-trai-a2p-declaration): Outbound AI calls in India have to be declared to your telecom operator first. The clauses, the dates, and the ten-day gap in the Gazette.
- [Where the 200 ms number comes from](https://narun.in/notes/200ms-human-response-time-voice-ai-source): The 200, 300, 500 and 800 ms claims in voice AI, traced to the paper, the sample and the statistic. Plus one sentence you can safely copy.
- [Rolling back a voice agent mid-call](https://narun.in/notes/voice-agent-rollback-calls-in-progress): A rollback protects the next caller. The ones already on the line are a separate job. What eight platforms document, and a one-page runbook.
- [Taking over an AI agent: what transfers](https://narun.in/notes/ai-agent-handover-what-can-be-transferred): Which accounts, numbers and workflows really move when you take over an AI agent, which you rebuild, and a sheet to fill in.
- [Repaired, valid and wrong](https://narun.in/notes/json-repair-truncated-output-wrong-values): I cut JSON after every character and gave the pieces to five repair and partial-JSON libraries. A half-written 12500 comes back as 125, and nothing complains.
- [Spoken digits to a phone number](https://narun.in/notes/parse-spoken-phone-number-double-triple-hindi): One Python file that reads "oh double seven" and "शून्य डबल सात" out of a transcript, and asks again when it can't be sure. With 96 test phrases as a CSV.
- [The splitter that pauses at "Shri."](https://narun.in/notes/voice-agent-sentence-splitter-test): I fed 72 phone replies to the sentence splitters in LiveKit, OpenAI's voice SDK and Pipecat, token by token, and counted every cut in the wrong place.
- [The dict field that's always empty](https://narun.in/notes/pydantic-dict-field-empty-structured-output): One Pydantic model, six Python libraries, and the schema each one really sends. In some of them a dict field can only be {}.
- [End-of-turn defaults, all in one place](https://narun.in/notes/voice-agent-end-of-turn-defaults): How long LiveKit, Pipecat, OpenAI Realtime, Deepgram, Vapi and others wait by default before they decide the caller is done. Read from source, with the waits that add up kept apart from the ones that don't.
- [Uptime promises for voice agents](https://narun.in/notes/ai-voice-agent-uptime-sla-what-vendors-commit-to): What 23 LLM, speech, phone and agent platform services put in writing about uptime, and what that adds up to for one phone call.
- [Customer service AI statistics, checked](https://narun.in/notes/customer-service-ai-statistics-checked): I traced 20 popular chatbot and customer service AI numbers to their original documents. Two were measured. Half are forecasts, and most of the ones now due can't be checked.
- [What counts as resolved](https://narun.in/notes/what-counts-as-resolved-ai-agent-same-logs): One made-up log of 1,000 conversations, scored with six vendors' published rules. The rate went from 37.5% to 68.8% and only the wording changed.
- [LangGraph retries, tested](https://narun.in/notes/langgraph-retry-policy-default-errors-tool-runs-twice): Which errors LangGraph's RetryPolicy retries depends on your HTTP client. I ran 50 real errors through it and counted the double orders.
- [MCP results and the 1 MiB limit](https://narun.in/notes/mcp-tool-result-too-large-1048576-byte-limit): Why a 600 KB MCP tool result breaks a 1 MiB limit, why the same tool only fails sometimes, and how to get big results through.
- [The span that never let go](https://narun.in/notes/opentelemetry-failed-to-detach-context-llm-streaming): What "Failed to detach context" means when you stream from an LLM, when you can ignore it, and when it files your next spans under a stream you already dropped.
- [Trimming history without breaking tool calls](https://narun.in/notes/trim-chat-history-tool-use-without-tool-result): I ran every window size through eight history trimmers. Some send a tool result without its call, one hides half of a parallel call, and the usual fix can hand you an empty list.
- [When nDCG goes above 1](https://narun.in/notes/rag-ndcg-above-1-duplicate-chunks): Three chunks from one correct document can score 2.13 out of 1. I put the same rankings through eight formulas to see which mistake gives which number.
- [Tools nobody put on the approval list](https://narun.in/notes/agent-tool-approval-unlisted-tools-run): Three agent SDKs, one fake shop server, and what happens to a tool you forgot to list, misspelled, or got from the MCP server a minute ago.
- [The line that went quiet](https://narun.in/notes/voice-agent-stops-hearing-caller-silent-websocket): How long each WebSocket client takes to notice that speech-to-text stopped answering, and the two checks that catch it.
- [Where your Pydantic limits end up](https://narun.in/notes/pydantic-field-constraints-structured-output-by-sdk): gt, le, pattern, max_length and friends through eight Python libraries. Some send them, some turn them into text, one refuses and one drops them.
- [What the model sees when a tool fails](https://narun.in/notes/agent-tool-raises-exception-crash-or-message): I broke one tool call in six ways across eight agent setups and saved the exact text the model got. When the tool crashed, two of them handed it the made-up database password.
- [How many past tickets to read](https://narun.in/notes/how-many-past-tickets-to-scope-ai-agent): 300 random tickets covered about 92% of the volume on two public datasets. One busy week of city requests did much worse, and looked finished anyway.
- [How long a chat bot should wait](https://narun.in/notes/whatsapp-bot-wait-time-multiple-messages): People send one thought in three messages. I measured what each second of waiting buys on three public chat logs, and the popular 3 seconds buys very little.
- [Your traces are a second copy of the chat](https://narun.in/notes/ai-agent-traces-customer-data-default-settings): Which agent libraries send customer messages and tool data out in their traces by default, where they send them, and the exact setting that stops it.
- [Do customers have a legal right to a human?](https://narun.in/notes/legal-right-to-human-instead-of-ai-agent): Which laws say a customer must be able to reach a person instead of your AI agent, who is too small to be covered, and a script that checks your bot's transcripts.
- [How many agent conversations to review](https://narun.in/notes/how-many-ai-agent-conversations-to-review-each-week): About 75 random conversations a week, plus the flagged ones. Why a percentage is the wrong unit, and what happens when your reviewer misses things.
- [What zero data retention leaves out](https://narun.in/notes/zero-data-retention-features-that-still-store-data): Which AI agent features keep customer data even with zero data retention, by provider, with the sentence in the docs that decides it and the setting to change.
- [Does input_tokens include the cache?](https://narun.in/notes/input-tokens-include-cached-tokens-by-sdk): I sent the same made-up Claude answer through the raw SDK and the big frameworks. The SDK says 1,000 input tokens, most of the others say 9,500, and both are right.
- [People needed after AI takes calls](https://narun.in/notes/how-many-human-agents-after-ai-takes-calls): If AI finishes 60% of the calls, how many people do the rest need? A grid, the break-even, and a simulation of the messy parts.
- [The filter that eats the code](https://narun.in/notes/voice-agent-tts-text-filter-removes-words): I ran 49 phone replies through the text filters that sit in front of the TTS. Some words vanish, some symbols survive, and the transcript shows neither.
- [The pass mark in an AI agent contract](https://narun.in/notes/ai-agent-acceptance-criteria-pass-mark-contract): A pass mark of 95 out of 100 lets an 8% failure agent through 18% of the time and fails a true 95% agent 38% of the time. Better numbers, a calculator and clause wording.
- [Where long IDs lose their last digits](https://narun.in/notes/ai-agent-tool-call-long-id-last-digits-wrong): I sent a 19-digit ID through eleven Python and Node agent SDKs and a pile of JSON parsers. Every Python SDK kept it. JavaScript and protobuf didn't, and nothing raised an error.

## Profiles

- https://github.com/yadavnarun
- https://www.linkedin.com/in/narunyadav/
- https://twitter.com/NarunYadav
- https://arxiv.org/abs/2410.17950

---
Narun Yadav · mail@narun.in · Book a free 30-min call: https://l.narun.in/meet · https://narun.in
_Last updated 2026-12-23._
