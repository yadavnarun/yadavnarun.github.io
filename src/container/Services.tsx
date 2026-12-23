import Link from "next/link";
import AnimateIn from "../components/AnimateIn";
import { meetUrl, bookCall, preloadBooking } from "../lib/track";

const services = [
  {
    number: "01",
    title: "AI Agents & Automation",
    description:
      "Voice agents that answer and make calls. Outreach agents that enrich leads and book meetings. WhatsApp and Telegram bots. Reports, decks and documents generated from your data. Scrapers and pipelines that feed your team every morning. Connected to the CRM, phone system and tools you already use.",
    ideal: "Businesses losing hours every week to a manual, repetitive process",
    cta: "Automate a process",
    topic: "automation",
    slug: "ai-automation",
  },
  {
    number: "02",
    title: "AI Product Engineering",
    description:
      "LLM pipelines, tool calling, speech-to-text and text-to-speech, RAG over your documents, and evals to pick the right model. Production-grade, not demo-grade.",
    ideal: "Startups whose AI feature works in the demo but not with real users",
    cta: "Ship my AI feature",
    topic: "ai",
    slug: "llm-application-development",
  },
  {
    number: "03",
    title: "MVP Sprint",
    description:
      "6-8 weeks from idea to a deployed product, on a stack that scales. You own the code, the infra and the docs at the end.",
    ideal: "Funded founders without a technical co-founder",
    cta: "Plan my MVP",
    topic: "mvp",
    slug: "mvp-development",
  },
  {
    number: "04",
    title: "Compliance & Architecture",
    description:
      "PCI DSS, SOC2 prep and security hardening for enterprise deals. Codebase and infra reviews: what breaks at scale and how to fix it. Kubernetes, observability, state machines.",
    ideal: "Teams blocked on an enterprise deal, or about to make a big technical bet",
    cta: "Book a review",
    topic: "review",
    slug: "pci-dss-soc2-compliance",
  },
];

const Services = () => {
  return (
    <section className="services" id="services">
      <div className="container">
        <AnimateIn className="services__header">
          <h2 className="services__title">What I build</h2>
        </AnimateIn>

        <div className="services__grid">
          {services.map((service) => (
            <AnimateIn key={service.topic} className="services__card">
              <div className="services__card-header">
                <h3 className="services__card-title">{service.title}</h3>
                <span className="services__card-number">{service.number}</span>
              </div>
              <p className="services__card-desc">{service.description}</p>
              <p className="services__card-ideal">
                <strong>IDEAL FOR:</strong> {service.ideal}
              </p>
              <div className="services__card-actions">
              <a
                href={meetUrl(service.topic)}
                target="_blank"
                rel="noopener noreferrer"
                className="services__card-cta"
                onClick={(e) => bookCall(e, "services", service.topic)}
                onMouseEnter={preloadBooking}
              >
                {service.cta}
              </a>
              <Link href={`/services/${service.slug}`} className="hero__secondary">
                Details →
              </Link>
              </div>
            </AnimateIn>
          ))}
        </div>
        <p className="page-section__more">
          Also: <Link href="/services/voice-ai-agents">voice AI agents</Link> ·{" "}
          <Link href="/services/ai-sales-outreach-agents">AI outreach agents</Link> ·{" "}
          <Link href="/services/whatsapp-telegram-bots">WhatsApp &amp; Telegram bots</Link> ·{" "}
          <Link href="/services/architecture-review">architecture reviews</Link> ·{" "}
          <Link href="/industries/debt-collection-ai">AI for debt collection</Link>
        </p>
      </div>
    </section>
  );
};

export default Services;
