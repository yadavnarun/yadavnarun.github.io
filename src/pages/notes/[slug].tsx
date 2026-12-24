import type { GetStaticPaths, GetStaticProps } from "next";
import Link from "next/link";
import Layout from "../../components/Layout";
import CodeBlock from "../../components/CodeBlock";
import RichText from "../../components/RichText";
import FinalCTA from "../../container/FinalCTA";
import data, { SITE, breadcrumbLd, isoDateTime, faqLd, noteBySlug, notes, offerBySlug, plain } from "../../lib/seo";
import { fullNotes, type Note, type NoteBlock } from "../../lib/notes";

const Block = ({ b }: { b: NoteBlock }) => {
  if (b.p) return <p className="page-section__p"><RichText>{b.p}</RichText></p>;
  if (b.list) return <ul className="page-list">{b.list.map((t) => <li key={t}><RichText>{t}</RichText></li>)}</ul>;
  if (b.steps) return <ol className="page-steps">{b.steps.map((t) => <li key={t}><RichText>{t}</RichText></li>)}</ol>;
  if (b.h3) return <h3 className="note__h3"><RichText>{b.h3}</RichText></h3>;
  if (b.code) return <CodeBlock {...b.code} />;
  if (b.diagram) return (
    <figure className="note-code note-code--diagram">
      <pre tabIndex={0} role="img" aria-label={b.diagram.caption}>{b.diagram.text}</pre>
      <figcaption>{b.diagram.caption}</figcaption>
    </figure>
  );
  if (b.bars) {
    const max = Math.max(...b.bars.rows.map((r) => r.value));
    return (
      <figure className="note-bars">
        <dl>
          {b.bars.rows.map((r) => (
            <div key={r.label} className="note-bars__row">
              <dt>{r.label}</dt>
              <dd><span className="note-bars__bar" style={{ width: `${(r.value / max) * 100}%` }} aria-hidden="true" /><span className="note-bars__val">{r.note || r.value}</span></dd>
            </div>
          ))}
        </dl>
        <figcaption>{b.bars.caption}</figcaption>
      </figure>
    );
  }
  if (!b.table) return null;
  const { caption, head, rows } = b.table;
  return (
    // Focusable so keyboard users can scroll a wide table sideways.
    <div className="note-table" tabIndex={0} role="region" aria-label={caption}>
      <table>
        <caption>{caption}</caption>
        <thead><tr>{head.map((h) => <th key={h} scope="col"><RichText>{h}</RichText></th>)}</tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r[0]}>
              {r.map((c, i) => i === 0
                ? <th key={i} scope="row"><RichText>{c}</RichText></th>
                : <td key={i} data-label={plain(head[i])}><RichText>{c}</RichText></td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

const Page = ({ note: n }: { note: Note }) => {
  const path = `/notes/${n.slug}`;
  const ld = [
    {
      "@type": "Article",
      "@id": `${SITE}${path}#article`,
      headline: n.h1,
      description: n.metaDesc,
      author: { "@id": `${SITE}/#person` },
      publisher: { "@id": `${SITE}/#person` },
      datePublished: isoDateTime(n.published),
      dateModified: isoDateTime(n.updated),
      mainEntityOfPage: `${SITE}${path}`,
      image: `${SITE}/og.png`,
      ...(n.sources.length ? { citation: n.sources.map(([, url]) => url) } : {}),
    },
    breadcrumbLd([{ name: "Home", path: "/" }, { name: "Notes", path: "/notes" }, { name: n.name, path }]),
    ...(n.faqs.length ? [faqLd(n.faqs)] : []),
  ];
  const cards = [
    ...n.related.map(noteBySlug).map((x) => ({ href: `/notes/${x!.slug}`, name: x!.name, short: x!.short, cta: "Read the note →" })),
    ...n.services.map(offerBySlug).map((o) => ({ href: o!.path, name: o!.name, short: o!.short, cta: "Learn more →" })),
  ];
  return (
    <Layout title={n.metaTitle} description={n.metaDesc} path={path} jsonLd={ld} ogType="article" published={n.published} modified={n.updated}>
      <section className="page-hero">
        <div className="container">
          <nav className="crumbs" aria-label="Breadcrumb">
            <Link href="/">Home</Link> / <Link href="/notes">Notes</Link> / <span>{n.name}</span>
          </nav>
          <h1 className="page-hero__title">{n.h1}</h1>
          <p className="page-hero__answer"><RichText>{n.answer}</RichText></p>
          <p className="hero__reassure">
            By <Link href="/about">{data.name}</Link> · {n.kind} · {n.minutes} min read · Updated <time dateTime={n.updated}>{n.updated}</time>
          </p>
        </div>
      </section>
      <nav className="note-toc" aria-label="On this page">
        <div className="container">
          <ol>{n.sections.map((s) => <li key={s.id}><a href={`#${s.id}`}>{s.h}</a></li>)}</ol>
        </div>
      </nav>
      {n.sections.map((s, i) => (
        <section key={s.id} id={s.id} className={`page-section note ${i % 2 ? "page-section--alt" : ""}`}>
          <div className="container">
            <h2 className="page-section__title">{s.h}</h2>
            {s.blocks.map((b, j) => <Block key={j} b={b} />)}
          </div>
        </section>
      ))}
      {n.faqs.length > 0 && <section className="faq">
        <div className="container">
          <h2 className="faq__title">Quick answers</h2>
          <div className="faq__list" style={{ marginTop: "var(--space-lg)" }}>
            {n.faqs.map((f) => (
              <details key={f.q} className="faq__item" open>
                <summary className="faq__q">{f.q}</summary>
                <p className="faq__a"><RichText>{f.a}</RichText></p>
              </details>
            ))}
          </div>
        </div>
      </section>}
      {n.sources.length > 0 && (
        <section className="page-section page-section--alt">
          <div className="container">
            <h2 className="page-section__title">Sources</h2>
            <ul className="page-list">
              {n.sources.map(([name, url]) => <li key={url}><a href={url}>{name}</a></li>)}
            </ul>
          </div>
        </section>
      )}
      <section className="page-section">
        <div className="container">
          <h2 className="page-section__title">Read next</h2>
          <div className="built__grid">
            {cards.map((c) => (
              <Link key={c.href} href={c.href} className="built__card">
                <h3 className="built__name">{c.name}</h3>
                <p className="built__desc">{c.short}</p>
                <span className="built__link">{c.cta}</span>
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
  paths: notes.map((n) => ({ params: { slug: n.slug } })),
  fallback: false,
});
export const getStaticProps: GetStaticProps = async ({ params }) => ({
  props: { note: fullNotes.find((n) => n.slug === params!.slug) },
});
export default Page;
