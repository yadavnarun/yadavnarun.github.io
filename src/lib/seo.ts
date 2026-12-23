import data from "../data/site.json";

export const SITE = data.site;
export type Service = (typeof data.services)[number];
export type Industry = (typeof data.industries)[number];
export type Work = (typeof data.work)[number];

export const allOffers = [
  ...data.services.map((s) => ({ ...s, path: `/services/${s.slug}` })),
  ...data.industries.map((s) => ({ ...s, path: `/industries/${s.slug}` })),
];
export const offerBySlug = (slug: string) => allOffers.find((o) => o.slug === slug);

export const personLd = {
  "@type": "Person",
  "@id": `${SITE}/#person`,
  name: data.name,
  url: `${SITE}/`,
  email: `mailto:${data.email}`,
  jobTitle: "AI consultant and engineer",
  description: data.bio,
  sameAs: data.sameAs,
  contactPoint: {
    "@type": "ContactPoint",
    contactType: "sales",
    email: data.email,
    url: data.meet,
    availableLanguage: ["English"],
  },
  knowsAbout: [
    "Voice AI agents", "LLM function calling", "AI automation", "Retrieval-augmented generation",
    "Speech recognition", "Text-to-speech", "PCI DSS", "SOC2", "Kubernetes", "AI sales outreach",
  ],
};

export const websiteLd = {
  "@type": "WebSite",
  "@id": `${SITE}/#website`,
  url: `${SITE}/`,
  name: data.name,
  publisher: { "@id": `${SITE}/#person` },
};

export const breadcrumbLd = (items: { name: string; path: string }[]) => ({
  "@type": "BreadcrumbList",
  itemListElement: items.map((it, i) => ({
    "@type": "ListItem",
    position: i + 1,
    name: it.name,
    item: `${SITE}${it.path}`,
  })),
});

export const faqLd = (faqs: { q: string; a: string }[]) => ({
  "@type": "FAQPage",
  mainEntity: faqs.map((f) => ({
    "@type": "Question",
    name: f.q,
    acceptedAnswer: { "@type": "Answer", text: f.a },
  })),
});

export default data;
