import data from "../data/site.json";
import notesIndex from "../data/notes-index.json";

export const SITE = data.site;
export type Service = (typeof data.services)[number];
export type Industry = (typeof data.industries)[number];
export type Work = (typeof data.work)[number];

export const allOffers = [
  ...data.services.map((s) => ({ ...s, path: `/services/${s.slug}` })),
  ...data.industries.map((s) => ({ ...s, path: `/industries/${s.slug}` })),
];
export const offerBySlug = (slug: string) => allOffers.find((o) => o.slug === slug);

/** What cards, the footer and the hub need. Full articles are in lib/notes.ts, for build time and the API only. */
export interface NoteCard {
  slug: string; name: string; kind: string; short: string; h1: string; updated: string; minutes: number; order: number;
  group: "Engineering" | "Reference"; services: string[];
}
export const notes = notesIndex as NoteCard[];
export const noteBySlug = (slug: string) => notes.find((n) => n.slug === slug);

/** Notes for a service, best match first: a note lists its services in order of relevance. */
export const notesFor = (offerSlugs: string[], max = 4) => {
  const rank = (n: NoteCard) => Math.min(...offerSlugs.map((s) => n.services.indexOf(s)).map((i) => (i < 0 ? 99 : i)));
  return notes.filter((n) => rank(n) < 99).sort((a, b) => rank(a) - rank(b) || a.order - b.order).slice(0, max);
};
export const topNotes = notes.slice(0, 5);

/** Google needs a full date and time with a time zone in structured data and flags a bare "2026-12-23" as invalid.
 *  Our data only holds days, so this uses noon UTC, which is the same calendar day almost everywhere. */
export const isoDateTime = (day: string) => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) throw new Error(`Expected a YYYY-MM-DD date, got "${day}"`);
  return `${day}T12:00:00Z`;
};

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

/** Structured data takes plain text, so drop inline Markdown. */
export const plain = (s: string) => s.replace(/\[([^\]]+)\]\([^)\s]+\)/g, "$1").replace(/\*\*|`/g, "").replace(/\*(\S[^*]*)\*/g, "$1");
export const faqLd = (faqs: { q: string; a: string }[]) => ({
  "@type": "FAQPage",
  mainEntity: faqs.map((f) => ({
    "@type": "Question",
    name: f.q,
    acceptedAnswer: { "@type": "Answer", text: plain(f.a) },
  })),
});

export default data;
