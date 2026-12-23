# PCI DSS and SOC2 engineering for startups with AI in the stack

URL: https://narun.in/services/pci-dss-soc2-compliance

Compliance frameworks are mostly paperwork until they meet your architecture. The engineering part is keeping sensitive data out of systems that shouldn't touch it (especially LLMs), locking down access, and producing logs an auditor will accept. I've done this for a voice AI system that takes card payments.

## Sound familiar?

- An enterprise prospect sent a security questionnaire you can't answer.
- Your AI system touches card or personal data and nobody knows the PCI scope.
- You had a security incident and need the architecture fixed at the root.

## What you get

- Data-flow map and PCI scope reduction
- Access control, VPN-gated admin and secrets management
- Audit logging and monitoring
- Infra hardening and policies mapped to SOC2 controls
- Evidence package for your auditor or compliance platform

## Done before, in production

- PCI DSS card capture in a voice AI system with no generative model in the card data path
- Locked down production after a security incident: VPN-gated access, a hardened perimeter and no further incidents
- AWS infrastructure under SOC compliance at Floworks

## Who you'll work with

Narun Yadav, AI consultant and engineer: founding engineer at Rifa (voice agents handling 100K+ calls a month) and Floworks (YC W23, function calling engine published on arXiv). He scopes, builds and hands over the work himself. More: https://narun.in/about

## How it works

1. 30-min call
2. Written scope with a fixed price per milestone
3. Working software every week, on your infrastructure
4. Handover: you own the code, accounts and docs

## FAQ

### Can an LLM be part of a PCI DSS compliant system?

Yes, as long as card data never reaches it. Detect the payment step, route card data through a separate PCI-scoped component, and redact it from transcripts, logs and recordings.

### Do you replace a compliance platform like Vanta or Drata?

No. Those platforms track controls and evidence. I do the engineering those controls require.

---
Narun Yadav · mail@narun.in · Book a free 30-min call: https://l.narun.in/meet · https://narun.in
_Last updated 2026-12-23._
