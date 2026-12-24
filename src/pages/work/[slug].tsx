import type { GetStaticPaths, GetStaticProps } from "next";
import Link from "next/link";
import Layout from "../../components/Layout";
import RichText from "../../components/RichText";
import FinalCTA from "../../container/FinalCTA";
import data, { SITE, breadcrumbLd, isoDateTime, notesFor, offerBySlug } from "../../lib/seo";

const Page = ({ slug }: { slug: string }) => {
  const w = data.work.find((x) => x.slug === slug)!;
  const path = `/work/${w.slug}`;
  const ld = [
    {
      "@type": "Article",
      headline: w.name,
      description: w.metaDesc,
      author: { "@id": `${SITE}/#person` },
      datePublished: isoDateTime(w.published),
      dateModified: isoDateTime(data.updated),
      mainEntityOfPage: `${SITE}${path}`,
      image: `${SITE}/og.png`,
    },
    breadcrumbLd([{ name: "Home", path: "/" }, { name: "Work", path: "/work" }, { name: w.name, path }]),
  ];
  return (
    <Layout title={w.metaTitle} description={w.metaDesc} path={path} jsonLd={ld} ogType="article" published={w.published}>
      <section className="page-hero">
        <div className="container">
          <nav className="crumbs" aria-label="Breadcrumb">
            <Link href="/">Home</Link> / <Link href="/work">Work</Link> / <span>{w.name.split(":")[0]}</span>
          </nav>
          <p className="built__kind">{w.role}</p>
          <h1 className="page-hero__title">{w.name}</h1>
          <p className="page-hero__answer">{w.answer}</p>
          <div className="proof__card-metrics">
            {w.metrics.map((m) => <span key={m} className="proof__card-metric">{m}</span>)}
          </div>
        </div>
      </section>
      {w.sections.map((s, i) => (
        <section key={s.h} className={`page-section note ${i % 2 ? "page-section--alt" : ""}`}>
          <div className="container">
            <h2 className="page-section__title">{s.h}</h2>
            {"p" in s && s.p && <p className="page-section__p"><RichText>{s.p}</RichText></p>}
            {"list" in s && s.list && <ul className="page-list">{s.list.map((l) => <li key={l}><RichText>{l}</RichText></li>)}</ul>}
          </div>
        </section>
      ))}
      <section className="page-section">
        <div className="container">
          <h2 className="page-section__title">Need something like this?</h2>
          <div className="built__grid">
            {w.services.map(offerBySlug).filter(Boolean).map((o) => (
              <Link key={o!.slug} href={o!.path} className="built__card">
                <h3 className="built__name">{o!.name}</h3>
                <p className="built__desc">{o!.short}</p>
                <span className="built__link">Learn more →</span>
              </Link>
            ))}
            {notesFor(w.services).slice(0, 3).map((n) => (
              <Link key={n.slug} href={`/notes/${n.slug}`} className="built__card">
                <h3 className="built__name">{n.name}</h3>
                <p className="built__desc">{n.short}</p>
                <span className="built__link">Read the note →</span>
              </Link>
            ))}
          </div>
        </div>
      </section>
      <FinalCTA />
    </Layout>
  );
};

export const getStaticPaths: GetStaticPaths = async () => ({
  paths: data.work.map((w) => ({ params: { slug: w.slug } })),
  fallback: false,
});
export const getStaticProps: GetStaticProps = async ({ params }) => ({ props: { slug: params!.slug } });
export default Page;
