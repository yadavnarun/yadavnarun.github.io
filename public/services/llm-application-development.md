# LLM application development: tool calling, RAG and evals for real users

URL: https://narun.in/services/llm-application-development

Most LLM features fail in production for the same reasons: unreliable tool calls, retrieval that misses the right document, no evals to catch regressions, and the wrong model for the cost. I fix those with tested tool orchestration, measured retrieval, eval suites and model benchmarks.

## Sound familiar?

- Your agent calls the wrong tool or the right tool with wrong arguments.
- RAG answers confidently from the wrong document.
- Every prompt change breaks something else and you only find out from users.
- You're paying for the biggest model because nobody has measured the alternatives.

## What you get

- Tool calling and agent orchestration, including parallel and async calls
- RAG pipelines with measured retrieval quality
- Eval suites built from real usage so changes are tested before release
- Model benchmarks across providers and open models for cost and quality
- Logging and tracing of every LLM and tool call

## Done before, in production

- Built Floworks' function calling execution engine, benchmarked against OpenAI and Anthropic (arXiv 2410.17950)
- Built semantic search over thousands of company filing PDFs
- Structured LLM tool call logging and graph-based flow testing at Rifa

## Who you'll work with

Narun Yadav, AI consultant and engineer: founding engineer at Rifa (voice agents handling 100K+ calls a month) and Floworks (YC W23, function calling engine published on arXiv). He scopes, builds and hands over the work himself. More: https://narun.in/about

## How it works

1. 30-min call
2. Written scope with a fixed price per milestone
3. Working software every week, on your infrastructure
4. Handover: you own the code, accounts and docs

## FAQ

### How do you test an LLM application?

With an eval suite: a set of real inputs with expected behaviour, scored automatically on every change. For agents, I also test tool choice and arguments, and generate test cases from production conversations.

### Should we fine-tune or use RAG?

Use RAG when the model needs your facts, and fine-tuning when it needs a behaviour or format it can't learn from a prompt. Most teams need good retrieval and evals before fine-tuning.

---
Narun Yadav · mail@narun.in · Book a free 30-min call: https://l.narun.in/meet · https://narun.in
_Last updated 2026-12-23._
