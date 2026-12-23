import Link from "next/link";
import Layout from "./Layout";
import FinalCTA from "../container/FinalCTA";
import { breadcrumbLd, SITE } from "../lib/seo";

interface Item { path: string; name: string; short: string; cta?: string }

const Cards = ({ items, as: H }: { items: Item[]; as: "h2" | "h3" }) => (
  <div className="built__grid">
    {items.map((it) => (
      <Link key={it.path} href={it.path} className="built__card">
        <H className="built__name">{it.name}</H>
        <p className="built__desc">{it.short}</p>
        <span className="built__link">{it.cta || "Learn more →"}</span>
      </Link>
    ))}
  </div>
);

const HubPage = ({ title, description, path, h1, intro, items, crumb, groups, children }: {
  title: string; description: string; path: string; h1: string; intro: string; items: Item[]; crumb: string;
  /** Split the cards under headings. Every group item must also be in `items`. */
  groups?: { h: string; p: string; items: Item[] }[];
  /** Extra sections between the cards and the call to action. */
  children?: React.ReactNode;
}) => (
  <Layout
    title={title}
    description={description}
    path={path}
    jsonLd={[
      breadcrumbLd([{ name: "Home", path: "/" }, { name: crumb, path }]),
      {
        "@type": "ItemList",
        itemListElement: items.map((it, i) => ({ "@type": "ListItem", position: i + 1, url: `${SITE}${it.path}`, name: it.name })),
      },
    ]}
  >
    <section className="page-hero">
      <div className="container">
        <nav className="crumbs" aria-label="Breadcrumb"><Link href="/">Home</Link> / <span>{crumb}</span></nav>
        <h1 className="page-hero__title">{h1}</h1>
        <p className="page-hero__answer">{intro}</p>
      </div>
    </section>
    {groups ? groups.map((g, i) => (
      <section key={g.h} className={`page-section ${i % 2 ? "page-section--alt" : ""}`}>
        <div className="container">
          <h2 className="page-section__title">{g.h}</h2>
          <p className="page-section__p">{g.p}</p>
          <Cards items={g.items} as="h3" />
        </div>
      </section>
    )) : (
      <section className="page-section"><div className="container"><Cards items={items} as="h2" /></div></section>
    )}
    {children}
    <FinalCTA />
  </Layout>
);

export default HubPage;
