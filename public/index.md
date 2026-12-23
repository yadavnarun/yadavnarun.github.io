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
