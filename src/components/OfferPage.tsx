import Link from "next/link";
import { HiArrowRight } from "react-icons/hi";
import Layout from "./Layout";
import FinalCTA from "../container/FinalCTA";
import data, { SITE, offerBySlug, breadcrumbLd, faqLd, notesFor } from "../lib/seo";
import { meetUrl, bookCall, preloadBooking } from "../lib/track";

type Offer = NonNullable<ReturnType<typeof offerBySlug>>;

const OfferPage = ({ offer, section }: { offer: Offer; section: "Services" | "Industries" }) => {
  const base = section === "Services" ? "/services" : "/industries";
  const related = offer.related.map(offerBySlug).filter(Boolean) as Offer[];
  const notes = notesFor([offer.slug]);
  const caseStudies = data.work.filter((w) => w.services.includes(offer.slug));
  const ld = [
    {
      "@type": "Service",
      "@id": `${SITE}${offer.path}#service`,
      name: offer.name,
      description: offer.metaDesc,
      serviceType: offer.name,
      provider: { "@id": `${SITE}/#person` },
      areaServed: "Worldwide",
      url: `${SITE}${offer.path}`,
    },
    breadcrumbLd([
      { name: "Home", path: "/" },
      { name: section, path: base },
      { name: offer.name, path: offer.path },
    ]),
    faqLd(offer.faqs),
  ];

  return (
    <Layout title={offer.metaTitle} description={offer.metaDesc} path={offer.path} jsonLd={ld}>
      <section className="page-hero">
        <div className="container">
          <nav className="crumbs" aria-label="Breadcrumb">
            <Link href="/">Home</Link> / <Link href={base}>{section}</Link> / <span>{offer.name}</span>
          </nav>
          <h1 className="page-hero__title">{offer.h1}</h1>
          <p className="page-hero__answer">{offer.answer}</p>
          <a
            href={meetUrl(offer.topic)}
            target="_blank"
            rel="noopener noreferrer"
            className="hero__cta"
            onClick={(e) => bookCall(e, `page:${offer.slug}`, offer.topic)}
                onMouseEnter={preloadBooking}
          >
            Book a free 30-min call <HiArrowRight />
          </a>
          <p className="hero__reassure">
            Free. No pitch deck. You leave with a plan either way.
          </p>
        </div>
      </section>

      <section className="page-section">
        <div className="container">
          <h2 className="page-section__title">Sound familiar?</h2>
          <ul className="page-list page-list--problems">
            {offer.problems.map((p) => <li key={p}>{p}</li>)}
          </ul>
        </div>
      </section>

      <section className="page-section page-section--alt">
        <div className="container">
          <h2 className="page-section__title">What you get</h2>
          <ul className="page-list">
            {offer.deliverables.map((p) => <li key={p}>{p}</li>)}
          </ul>
        </div>
      </section>

      <section className="page-section">
        <div className="container">
          <h2 className="page-section__title">Done before, in production</h2>
          <ul className="page-list page-list--proof">
            {offer.proof.map((p) => <li key={p}>{p}</li>)}
          </ul>
          {caseStudies.length > 0 && (
            <p className="page-section__more">
              Read the case study:{" "}
              {caseStudies.map((w, i) => (
                <span key={w.slug}>
                  {i > 0 && " · "}
                  <Link href={`/work/${w.slug}`}>{w.name.split(":")[0]}</Link>
                </span>
              ))}
            </p>
          )}
        </div>
      </section>

      <section className="page-section page-section--alt">
        <div className="container offer-who">
          {data.photo && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={data.photo} alt="Narun Yadav" width={96} height={96} className="why__photo" loading="lazy" />
          )}
          <h2 className="page-section__title">Who&apos;s building this</h2>
          <p className="offer-who__text">
            Me. Founding engineer at Rifa (voice agents, 100K+ calls a month) and Floworks (YC W23, function calling
            engine on arXiv). I scope it, build it and ship it. No junior team in the middle.
          </p>
          <p className="page-section__more">
            <Link href="/about">More about me</Link> · <Link href="/work">Case studies</Link>
          </p>
        </div>
      </section>

      <section className="page-section">
        <div className="container">
          <h2 className="page-section__title">How it works</h2>
          <ol className="page-steps">
            <li><strong>30-min call.</strong> You explain the problem; I say honestly whether I&apos;m the right person.</li>
            <li><strong>Written scope.</strong> Milestones, timeline and a fixed price per milestone.</li>
            <li><strong>Build.</strong> Working software every week, on your infrastructure.</li>
            <li><strong>Handover.</strong> You own the code, accounts and docs.</li>
          </ol>
        </div>
      </section>

      <section className="faq">
        <div className="container">
          <h2 className="faq__title">{offer.name}: questions</h2>
          <div className="faq__list" style={{ marginTop: "var(--space-lg)" }}>
            {offer.faqs.map((f) => (
              <details key={f.q} className="faq__item" open>
                <summary className="faq__q">{f.q}</summary>
                <p className="faq__a">{f.a}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      {notes.length > 0 && (
        <section className="page-section page-section--alt">
          <div className="container">
            <h2 className="page-section__title">Notes on this</h2>
            <div className="built__grid">
              {notes.map((n) => (
                <Link key={n.slug} href={`/notes/${n.slug}`} className="built__card">
                  <h3 className="built__name">{n.name}</h3>
                  <p className="built__desc">{n.short}</p>
                  <span className="built__link">Read the note →</span>
                </Link>
              ))}
            </div>
          </div>
        </section>
      )}

      {related.length > 0 && (
        <section className={`page-section ${notes.length ? "" : "page-section--alt"}`}>
          <div className="container">
            <h2 className="page-section__title">Related</h2>
            <div className="built__grid">
              {related.map((r) => (
                <Link key={r.slug} href={r.path} className="built__card">
                  <h3 className="built__name">{r.name}</h3>
                  <p className="built__desc">{r.short}</p>
                  <span className="built__link">Learn more →</span>
                </Link>
              ))}
            </div>
          </div>
        </section>
      )}

      <FinalCTA />
    </Layout>
  );
};

export default OfferPage;
