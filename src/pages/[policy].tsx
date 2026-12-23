import type { GetStaticPaths, GetStaticProps } from "next";
import Link from "next/link";
import Layout from "../components/Layout";
import LegalText from "../components/LegalText";
import legal from "../data/legal.json";

type Section = { h: string; p?: string[]; list?: string[]; after?: string[] };

// /terms, /privacy, /refund-policy and /delivery-policy, all from legal.json.
// Every tool on a narun.in subdomain links to these instead of keeping a copy.
const Policy = ({ slug }: { slug: string }) => {
  const d = legal.policies.find((x) => x.slug === slug)!;
  return (
    <Layout title={d.title} description={d.description} path={`/${d.slug}`} noindex>
      <section className="page-hero">
        <div className="container">
          <nav className="crumbs" aria-label="Breadcrumb"><Link href="/">Home</Link> / <span>{d.nav}</span></nav>
          <h1 className="page-hero__title">{d.h1}</h1>
          <p className="page-hero__answer">{d.intro}</p>
          <p className="crumbs">Last updated <time dateTime={legal.updated}>{legal.updated}</time></p>
        </div>
      </section>
      <section className="page-section legal">
        <div className="container">
          {(d.sections as Section[]).map((s) => (
            <div key={s.h} className="legal__section">
              <h2 className="page-section__title">{s.h}</h2>
              {s.p?.map((t) => <p key={t} className="page-section__p"><LegalText>{t}</LegalText></p>)}
              {s.list && <ul className="page-list">{s.list.map((t) => <li key={t}><LegalText>{t}</LegalText></li>)}</ul>}
              {s.after?.map((t) => <p key={t} className="page-section__p"><LegalText>{t}</LegalText></p>)}
            </div>
          ))}
        </div>
      </section>
    </Layout>
  );
};

export const getStaticPaths: GetStaticPaths = async () => ({
  paths: legal.policies.map((d) => ({ params: { policy: d.slug } })),
  fallback: false,
});
export const getStaticProps: GetStaticProps = async ({ params }) => ({ props: { slug: params!.policy } });
export default Policy;
