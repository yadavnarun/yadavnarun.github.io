# Floworks (YC W23): function calling engine, WhatsApp platform and outreach agents

URL: https://narun.in/work/floworks-function-calling
Role: Founding Engineer
Key numbers: arXiv 2410.17950; YC W23; $250K LOI pipeline; >2% meeting rate; 99.95% uptime

At Floworks I built a function calling execution engine published on arXiv, the WhatsApp platform that helped the company get into YC W23, and the autonomous cold email and LinkedIn agent the company pivoted to.

## Function calling engine

Function calling is how an LLM uses your software: it has to pick the right API and fill in every field correctly. Our engine gave the model short instructions, then checked every call with validators written in plain code. If something was wrong, the validator said exactly what, and the model tried again. It could also plan several calls in one go. The work is published as [arXiv 2410.17950](https://arxiv.org/abs/2410.17950). I'm one of its ten authors.

## What the benchmark showed

- **The test:** 200 CRM tasks on the HubSpot API. 142 needed one API call, 58 needed two.
- **One call:** 90.1% of tasks fully correct, against 78.2% for Claude 3 Opus and 51.4% for GPT-4o.
- **Two calls:** 96.6%, against 87.9% and 48.3%.
- **Speed:** 2.29 seconds per call, against 2.92 for GPT-4o and 15.3 for Claude 3 Opus.
- **Cost:** $1.60 per 1,000 queries, against $4.14 for GPT-4o and $46.70 for Claude 3 Opus.
- **The fine print:** it's our own benchmark, on one CRM, from October 2024. Models have moved on since. Checking the model's work with plain code is the part worth copying.

## WhatsApp platform

The first product: a WhatsApp platform that attracted $250K in letters of intent and contributed to the YC W23 acceptance.

## Outreach agents

- Led the technical pivot from WhatsApp to cold outreach
- Autonomous cold email and LinkedIn agent with campaign execution, multi-database lead enrichment and follow-up sequencing
- Meeting booking infrastructure; >2% meeting booking rate at scale

## Infrastructure

AWS at 99.95% uptime under SOC compliance, with Terraform and GitHub Actions CI/CD.

---
Narun Yadav · mail@narun.in · Book a free 30-min call: https://l.narun.in/meet · https://narun.in
_Last updated 2026-12-23._
