import type { NextPage } from "next";
import Layout from "../components/Layout";
import Hero from "../container/Hero";
import Problem from "../container/Problem";
import Credibility from "../container/Credibility";
import Services from "../container/Services";
import Built from "../container/Built";
import Proof from "../container/Proof";
import WhyMe from "../container/WhyMe";
import Process from "../container/Process";
import FAQ, { faqs } from "../container/FAQ";
import FinalCTA from "../container/FinalCTA";
import data, { isoDateTime, SITE, faqLd } from "../lib/seo";

const TITLE = "Narun Yadav | AI Consultant for AI Agent Integration";
const DESC =
  "AI agents, voice bots and automations that run in production. Founding engineer at Rifa and Floworks (YC W23): 100K+ AI calls a month. Free 30-min call.";

const Home: NextPage = () => (
  <Layout
    title={TITLE}
    description={DESC}
    path="/"
    jsonLd={[
      {
        "@type": "ProfessionalService",
        "@id": `${SITE}/#service`,
        name: "Narun Yadav: AI agents, automation and production engineering",
        url: `${SITE}/`,
        image: `${SITE}/og.png`,
        founder: { "@id": `${SITE}/#person` },
        areaServed: "Worldwide",
        hasOfferCatalog: {
          "@type": "OfferCatalog",
          name: "Services",
          itemListElement: data.services.map((s) => ({
            "@type": "Offer",
            itemOffered: { "@type": "Service", name: s.name, url: `${SITE}/services/${s.slug}` },
          })),
        },
      },
      {
        "@type": "ScholarlyArticle",
        name: "Benchmarking Floworks against OpenAI & Anthropic: A Novel Framework for Enhanced LLM Function Calling",
        url: "https://arxiv.org/abs/2410.17950",
        datePublished: isoDateTime("2024-10-23"),
        author: [
          ...["Nirav Bhan", "Shival Gupta", "Sai Manaswini", "Ritik Baba"].map((name) => ({ "@type": "Person", name })),
          { "@id": `${SITE}/#person` },
          ...["Hillori Desai", "Yash Choudhary", "Aman Pawar", "Sarthak Shrivastava", "Sudipta Biswas"].map((name) => ({ "@type": "Person", name })),
        ],
      },
      faqLd(faqs),
    ]}
  >
    <Hero />
    <Credibility />
    <Problem />
    <Services />
    <Built />
    <Proof />
    <WhyMe />
    <Process />
    <FAQ />
    <FinalCTA />
  </Layout>
);

export default Home;
