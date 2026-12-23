import { useState } from "react";
import Link from "next/link";
import { HiChevronDown, HiChevronUp } from "react-icons/hi";
import AnimateIn from "../components/AnimateIn";

const caseStudies = [
  {
    company: "Rifa",
    href: "/work/rifa-voice-ai",
    role: "Founding Engineer",
    summary:
      "Rebuilt the voice bot from scratch on state machines and WebSockets: 50% lower latency, 100K+ monthly calls. Designed PCI DSS card capture with a BERT classifier (no generative model in the data path). Built in-house ASR that transcribes 25K calls/day, human and AI.",
    details: [
      "Rebuilt voice bot on state machines and WebSockets: 50% lower latency, 100K+ monthly calls",
      "PCI DSS card capture with a BERT classifier, keeping generative models out of the card data path",
      "In-house ASR transcribing 25K calls/day: human agents' calls as well as the AI's",
      "Graph-based testing framework: HDBSCAN-driven test case generation from production conversations, structured LLM tool call logging, static/dynamic flow validation",
      "VPN-gated access controls and a hardened perimeter around production",
      "GCP migration, Kubernetes deployment with full observability (OpenTelemetry, SignOz), reducing infrastructure downtime",
      "Evaluated 10+ TTS models → Kyutai streaming model eliminated buffering entirely: 800ms → 250ms latency",
    ],
    metrics: ["$500K+/mo recovery", "100K+ calls/mo", "70% TTS latency cut", "25K calls/day ASR"],
  },
  {
    company: "Floworks (YC W23)",
    href: "/work/floworks-function-calling",
    role: "Founding Engineer",
    summary:
      "Built the function calling execution engine (arXiv 2410.17950): parallel/async tool orchestration benchmarked against OpenAI and Anthropic. Earlier, built the WhatsApp platform that attracted $250K in LOIs and contributed to YC W23 acceptance.",
    details: [
      "Function calling execution engine (arXiv 2410.17950): parallel/async tool orchestration benchmarked against OpenAI and Anthropic",
      "WhatsApp platform that attracted $250K in LOIs and contributed to YC W23 acceptance",
      "Autonomous cold email and LinkedIn agent: campaign execution, multi-database lead enrichment, follow-up sequencing, >2% meeting booking rate at scale",
      "Led the technical pivot from WhatsApp to cold outreach and built the campaign, sequencing, and meeting-booking infrastructure",
      "AWS infrastructure at 99.95% uptime under SOC compliance, Terraform IaC, GitHub Actions CI/CD",
    ],
    metrics: ["arXiv 2410.17950", "YC W23", "$250K LOI pipeline", "99.95% uptime"],
  },
];

const Proof = () => {
  const [expanded, setExpanded] = useState(false);

  return (
    <section className="proof" id="proof">
      <div className="container">
        <AnimateIn className="proof__header">
          <h2 className="proof__title">Where I&apos;ve shipped</h2>
          <button
            className="proof__toggle"
            aria-expanded={expanded}
            onClick={() => setExpanded(!expanded)}
          >
            {expanded ? (
              <>Less <HiChevronUp /></>
            ) : (
              <>Details <HiChevronDown /></>
            )}
          </button>
        </AnimateIn>

        <div className="proof__grid">
          {caseStudies.map((study, index) => (
            <AnimateIn
              key={index}
              className={`proof__card ${expanded ? "proof__card--expanded" : ""}`}
            >
              <p className="proof__card-company">{study.company}</p>
              <h3 className="proof__card-role">{study.role}</h3>

              <div className="proof__card-body">
                <p className="proof__card-desc">{study.summary}</p>
                <ul className="proof__card-details">
                  {study.details.map((detail, i) => (
                    <li key={i}>{detail}</li>
                  ))}
                </ul>
              </div>

              <Link href={study.href} className="hero__secondary proof__case-link">Read the case study →</Link>

              <div className="proof__card-metrics">
                {study.metrics.map((metric, i) => (
                  <span key={i} className="proof__card-metric">
                    {metric}
                  </span>
                ))}
              </div>
            </AnimateIn>
          ))}
        </div>
      </div>
    </section>
  );
};

export default Proof;
