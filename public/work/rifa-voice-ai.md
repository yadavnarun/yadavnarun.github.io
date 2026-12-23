# Rifa: voice AI for debt collection at 100K+ calls a month

URL: https://narun.in/work/rifa-voice-ai
Role: Founding Engineer
Key numbers: $500K+/mo recovered; 100K+ calls/mo; 800ms → 250ms TTS latency; 25K calls/day ASR (human + AI)

At Rifa I rebuilt the voice bot from scratch, built in-house speech recognition and designed a PCI-compliant payment flow. The system handles 100K+ calls and chats a month and recovers $500K+ a month.

## The problem

The first voice bot worked in demos but was slow and hard to change. Long pauses made calls feel robotic, and there was no reliable way to test conversation flows before release.

## What I built

- A new voice bot on state machines and WebSockets: 50% lower latency and predictable call flows
- In-house ASR that transcribes 25K calls a day: human agents' calls as well as the AI's
- A TTS evaluation across 10+ models; the chosen streaming model removed buffering and cut latency from 800ms to 250ms
- PCI DSS card capture using a BERT classifier, with no generative model in the card data path
- A graph-based testing framework that clusters production conversations with HDBSCAN to generate test cases, plus structured logging of LLM tool calls
- GCP migration and Kubernetes deployment with OpenTelemetry and SigNoz observability
- VPN-gated access and a hardened perimeter around production

## Result

100K+ calls and chats a month, $500K+ a month recovered, and a platform the team can change and test with confidence.

## What I'd do the same way again

- **Let a state machine run the call and let the model fill in the words.** The steps that must happen always happen, whatever the caller says.
- **Pick the voice by testing it.** I tried 10+ text-to-speech models. The winner started streaming audio in 250ms, where the old one took 800ms.
- **Keep card data out from day one.** Here's [how the card step works without the LLM](https://narun.in/notes/ai-voice-agent-card-payments).
- **Get your tests from real calls.** I later [measured that idea on 10,042 public chats](https://narun.in/notes/ai-agent-test-cases).
- **Put the calling rules in code.** Call hours, call limits and stop requests [shouldn't be up to a model](https://narun.in/notes/ai-debt-collection-call-rules).

---
Narun Yadav · mail@narun.in · Book a free 30-min call: https://l.narun.in/meet · https://narun.in
_Last updated 2026-12-23._
