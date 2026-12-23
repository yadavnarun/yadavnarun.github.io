import Link from "next/link";
import Layout from "./Layout";
import FinalCTA from "../container/FinalCTA";
import { breadcrumbLd, SITE } from "../lib/seo";

interface Item { path: string; name: string; short: string }

const HubPage = ({ title, description, path, h1, intro, items, crumb }: {
  title: string; description: string; path: string; h1: string; intro: string; items: Item[]; crumb: string;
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
    <section className="page-section">
      <div className="container">
        <div className="built__grid">
          {items.map((it) => (
            <Link key={it.path} href={it.path} className="built__card">
              <h2 className="built__name">{it.name}</h2>
              <p className="built__desc">{it.short}</p>
              <span className="built__link">Learn more →</span>
            </Link>
          ))}
        </div>
      </div>
    </section>
    <FinalCTA />
  </Layout>
);

export default HubPage;
