# Voice AI agent development for real phone calls at scale

URL: https://narun.in/services/voice-ai-agents

A production voice agent needs more than an LLM and a TTS voice: streaming speech-to-text, a dialogue layer that keeps the call on track, sub-second response times, telephony integration, and compliance for anything sensitive said on the call. I've built and run that stack at 100K+ calls a month.

## Sound familiar?

- Your voice bot demo sounds good, but callers talk over it and it loses the thread.
- Latency is over a second and calls feel robotic.
- You need to take card payments or personal data on calls and can't put an LLM in that path.
- You can't tell why calls fail because there's no testing or observability.

## What you get

- Inbound or outbound voice agent on your telephony provider
- Streaming ASR and TTS chosen by benchmark for your language and accent mix
- State-machine dialogue design so calls stay on script where they must
- PCI DSS-safe card capture and redaction where needed
- Test suite generated from real conversations, plus call analytics

## Done before, in production

- Rebuilt Rifa's voice bot from scratch on state machines and WebSockets: 50% lower latency, 100K+ calls a month
- Evaluated 10+ TTS models; a streaming model cut response latency from 800ms to 250ms
- Built in-house ASR that transcribes 25K calls a day, human and AI
- Designed PCI DSS card capture with a BERT classifier, with no generative model in the card data path
- Graph-based testing framework that generates test cases from production conversations

## Who you'll work with

Narun Yadav, AI consultant and engineer: founding engineer at Rifa (voice agents handling 100K+ calls a month) and Floworks (YC W23, function calling engine published on arXiv). He scopes, builds and hands over the work himself. More: https://narun.in/about

## How it works

1. 30-min call
2. Written scope with a fixed price per milestone
3. Working software every week, on your infrastructure
4. Handover: you own the code, accounts and docs

## FAQ

### How fast should a voice AI agent respond?

Callers notice gaps above roughly 500 to 800 milliseconds. With streaming ASR, a fast LLM call and streaming TTS, responses around 250 to 500 milliseconds are achievable in production.

### Can a voice AI agent take card payments?

Yes, if the card data never reaches a generative model. The pattern I use detects the payment step with a classifier and routes card digits through a PCI-scoped path with redaction in recordings and transcripts.

### Which voice AI stack do you use?

It depends on language, latency and cost targets. I benchmark ASR, LLM and TTS options for your calls rather than defaulting to one vendor.

---
Narun Yadav · mail@narun.in · Book a free 30-min call: https://l.narun.in/meet · https://narun.in
_Last updated 2026-12-23._
