---
name: Questions to ask an AI consultant
kind: Hiring
short: 14 questions, what a good answer sounds like, when to walk away, and how I'd answer each one myself.
metaTitle: 14 Questions to Ask an AI Consultant Before You Hire
metaDesc: What to ask an AI consultant before you pay: proof, API keys, running costs, tests and handover. With good answers, red flags and my own answers.
h1: 14 questions to ask an AI consultant before you hire one
published: 2026-12-23
updated: 2026-12-23
order: 14
group: Reference
services: ai-automation, architecture-review, llm-application-development, mvp-development
related: ai-agent-handover-what-can-be-transferred, ai-agent-test-cases, ai-voice-agent-card-payments, what-counts-as-resolved-ai-agent-same-logs, customer-service-ai-statistics-checked, how-many-past-tickets-to-scope-ai-agent, ai-agent-traces-customer-data-default-settings, zero-data-retention-features-that-still-store-data, ai-agent-acceptance-criteria-pass-mark-contract
---

Ask what they have running with real users, who writes the code, how you'll both know it works before launch, whose accounts and API keys it runs on, what it costs to run at ten times the volume, and what happens if they vanish. All 14 are below, with what a good answer sounds like and how I'd answer them myself.

## The 14 questions

^ Copy this into a doc and fill it in during the call.
| Ask this | Good answer | Walk away if |
|---|---|---|
| 1. What do you have running with real users? | Names a system, how much it handles and what broke along the way | Every example is a demo |
| 2. Who writes the code? | A named person, and they're on the call | You meet the builders after you sign |
| 3. Do we even need AI for this? | Splits your process into steps that need AI and steps that need plain code | Every problem gets an agent |
| 4. What's the smallest thing we can pay you for first? | One small piece, fixed price, with a clear point where you can stop | A long contract before anything works |
| 5. How will we know it works before launch? | A test set made from your own past cases, a pass mark, and a named person who signs off | "Don't worry, we'll test it" |
| 6. What does it do when it's wrong? | Stops, asks a person and logs what happened | "It's very accurate" |
| 7. Whose accounts and API keys does it run on? | Yours, from day one | Theirs, billed to you as one mystery number |
| 8. What does it cost to run each month, now and at 10x? | A cost per call or per document, with the assumptions written down | "AI is cheap now" |
| 9. Where does our data go? | Lists every provider, what each one gets and how long they keep it | They can't name the providers |
| 10. Who owns the code, the prompts and the tests? | You do, in writing | You get a login to their platform |
| 11. What if you disappear halfway? | Code in your repo from the first week, docs with every milestone | "That won't happen" |
| 12. What happens to the price if the scope changes? | You both agree a new price in writing before the work starts | The meter just keeps running |
| 13. How much of our team's time do you need? | Says who they need, for what, and how often | "None at all" |
| 14. Who watches it after launch? | Alerts, logs your team can read, and an off switch you control | "It runs itself" |

## How I'd answer them

Only fair. I'm an AI consultant, so here are my answers to my own list.

- **1. Real users.** [Voice agents for debt collection](/work/rifa-voice-ai) that handle 100K+ calls and chats a month. I'm also a co-author of a [published paper on function calling](/work/floworks-function-calling), if you want to check the technical side.
- **2. Who writes the code.** Me. The person on the first call is the person who builds it.
- **3. Do you need AI.** Sometimes you don't. If plain code or something off the shelf does the job, I'll say so on the first call.
- **4. Smallest first step.** One milestone at a fixed price, or an [architecture review](/services/architecture-review): one to two weeks, ends in a written plan.
- **5. Knowing it works.** Real inputs with expected results, scored on every change. For agents I pull the tests from past conversations. I [measured how well that works](/notes/ai-agent-test-cases) on 10,042 chats.
- **6. When it's wrong.** Steps where a mistake costs you money get a human check. Everything is logged, with alerts.
- **7. Accounts and keys.** Yours. It runs on your cloud, on your accounts, so you see the bill yourself.
- **8. Running cost.** I test models on your actual task and show you quality next to cost. The priciest one often isn't needed.
- **9. Data.** I map where sensitive data goes before I build. Card numbers, for example, [never reach the model](/notes/ai-voice-agent-card-payments).
- **10. Ownership.** You own all of it.
- **11. If I disappear.** Fair worry, it's just me. That's why the code lives in your repo, you see working software every week, and docs and handover are part of every milestone. Another engineer can pick it up from there.
- **12. Price.** Fixed per milestone, agreed in writing. It changes only if we both agree.
- **13. Your time.** A free 30-minute call to start. After that I need someone who knows the process to try each week's version and tell me what's off.
- **14. After launch.** You get logs, alerts, docs and a walkthrough, so your team can run it without me.

## Start with a small test, not a big contract

Whoever you hire, don't start with the full build. Start with something small that can fail cheaply. Write this down together before anyone opens an editor.

1. Pick one process and one number you want to move.
2. Collect 50 to 100 real past cases. Include the ugly ones.
3. Write the pass mark now. For example: handles 9 out of 10 without help and never promises a refund.
4. Name the one person who says yes or no at the end.
5. Decide today what happens if it misses the mark: fix it once, change the plan or stop.

## When you should skip the consultant

I'd rather lose the project than build something you didn't need. Skip it if:

- An off-the-shelf tool already does the job. Buy the tool.
- The task comes up a few times a month. A checklist is cheaper.
- Nobody on your team can describe how the job gets done today. Write that down first, then call someone.
- You want AI because everyone else has it. Find the annoying process first.

## Quick answers

### What should I prepare before the first call with an AI consultant?

One process you want off your plate, how often it happens, who does it now, and a few real examples. That's enough to tell whether it's worth automating.

### Is a solo AI consultant better than an agency?

Depends on the job. With a solo consultant, the person you meet does the work, but there's a limit to how much they can build at once. An agency has more hands, so ask exactly who will be on your project and whether you can talk to them first.

### How do AI consultants charge?

Usually by the hour, by the project or by milestone. I do a fixed price per milestone so you know the full cost before work starts. Either way, ask for the monthly running cost as a separate number, because you'll pay that long after the project ends.
