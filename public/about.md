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

## Profiles

- https://github.com/yadavnarun
- https://www.linkedin.com/in/narunyadav/
- https://twitter.com/NarunYadav
- https://arxiv.org/abs/2410.17950

---
Narun Yadav · mail@narun.in · Book a free 30-min call: https://l.narun.in/meet · https://narun.in
_Last updated 2026-12-23._
