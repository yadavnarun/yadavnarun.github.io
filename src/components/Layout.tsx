import Head from "next/head";
import Link from "next/link";
import Navbar from "./Navbar";
import StickyCTA from "./StickyCTA";
import data, { SITE, topNotes, personLd, websiteLd, isoDateTime } from "../lib/seo";
import legal from "../data/legal.json";
import { EMAIL, GITHUB_URL, RESUME_URL } from "../lib/track";

interface Props {
  title: string;
  description: string;
  path: string;
  jsonLd?: object[];
  ogType?: string;
  /** schema.org page type, e.g. "ProfilePage" on /about (one page entity per URL). */
  pageType?: "WebPage" | "ProfilePage";
  /** Keep the page out of search and AI files: 404, contact and policies. These
   *  have no Markdown twin and aren't in the sitemap. */
  noindex?: boolean;
  /** Dates for articles and case studies; other pages use the site-wide date. */
  published?: string;
  modified?: string;
  children: React.ReactNode;
}

const Layout = ({ title, description, path, jsonLd = [], ogType = "website", pageType = "WebPage", noindex = false, published, modified = data.updated, children }: Props) => {
  const url = `${SITE}${path === "/" ? "/" : path}`;
  const mdPath = path === "/" ? "/index.md" : `${path}.md`;
  const webPage = {
    "@type": pageType,
    "@id": `${url}#webpage`,
    ...(pageType === "ProfilePage" ? { mainEntity: { "@id": `${SITE}/#person` } } : {}),
    url,
    name: title,
    description,
    dateModified: isoDateTime(modified),
    inLanguage: "en",
    isPartOf: { "@id": `${SITE}/#website` },
    about: { "@id": `${SITE}/#person` },
    // Lets agents book directly instead of guessing where the CTA goes.
    potentialAction: {
      "@type": "ScheduleAction",
      name: "Book a free 30-minute call",
      target: { "@type": "EntryPoint", urlTemplate: data.meet, actionPlatform: "https://schema.org/DesktopWebPlatform" },
    },
  };
  const graph = { "@context": "https://schema.org", "@graph": [personLd, websiteLd, webPage, ...jsonLd] };
  return (
    <div className="app">
      <Head>
        <title>{title}</title>
        <meta name="viewport" content="initial-scale=1.0, width=device-width" />
        <meta name="description" content={description} />
        <link rel="canonical" href={url} />
        <meta name="robots" content={noindex ? "noindex, follow" : "index, follow, max-image-preview:large, max-snippet:-1"} />
        <meta name="theme-color" content="#0a0a0a" />
        <meta name="author" content={data.name} />
        <link rel="icon" href="/favicon.ico" sizes="any" />
        <link rel="icon" href="/icon.svg" type="image/svg+xml" />
        <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
        <link rel="alternate" type="text/plain" title="llms.txt" href="/llms.txt" />
        {!noindex && <link rel="alternate" type="text/markdown" title="Markdown" href={mdPath} />}
        <noscript>
          <style>{`.animate-out{opacity:1!important;transform:none!important}`}</style>
        </noscript>
        <meta property="og:type" content={ogType} />
        {published && <meta property="article:published_time" content={isoDateTime(published)} />}
        {published && <meta property="article:modified_time" content={isoDateTime(modified)} />}
        <meta property="og:site_name" content={data.name} />
        <meta property="og:locale" content="en_US" />
        <meta property="og:url" content={url} />
        <meta property="og:title" content={title} />
        <meta property="og:description" content={description} />
        <meta property="og:image" content={`${SITE}/og.png`} />
        <meta property="og:image:width" content="1200" />
        <meta property="og:image:height" content="630" />
        <meta property="og:image:alt" content="Narun Yadav: I turn demos into production" />
        <meta name="twitter:card" content="summary_large_image" />
        <meta name="twitter:title" content={title} />
        <meta name="twitter:description" content={description} />
        <meta name="twitter:image" content={`${SITE}/og.png`} />
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(graph) }} />
      </Head>
      <Navbar />
      <main>{children}</main>
      <footer className="site-footer">
        <div className="container site-footer__grid">
          <div>
            <p className="site-footer__head">Services</p>
            {data.services.map((s) => (
              <Link key={s.slug} href={`/services/${s.slug}`}>{s.name}</Link>
            ))}
          </div>
          <div>
            <p className="site-footer__head">Industries</p>
            {data.industries.map((s) => (
              <Link key={s.slug} href={`/industries/${s.slug}`}>{s.name}</Link>
            ))}
            <p className="site-footer__head site-footer__head--gap">Work</p>
            {data.work.map((w) => (
              <Link key={w.slug} href={`/work/${w.slug}`}>{w.name.split(":")[0]} case study</Link>
            ))}
            <p className="site-footer__head site-footer__head--gap">Notes</p>
            {topNotes.map((n) => (
              <Link key={n.slug} href={`/notes/${n.slug}`}>{n.name}</Link>
            ))}
            <Link href="/notes">All notes</Link>
          </div>
          <div>
            <p className="site-footer__head">Narun Yadav</p>
            <Link href="/about">About</Link>
            <a href={`mailto:${EMAIL}`}>{EMAIL}</a>
            <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer">GitHub</a>
            <a href={data.sameAs[1]} target="_blank" rel="noopener noreferrer">LinkedIn</a>
            <a href={RESUME_URL} target="_blank" rel="noopener noreferrer">Resume</a>
            <p className="site-footer__head site-footer__head--gap">Legal</p>
            <Link href="/contact">Contact</Link>
            {legal.policies.map((d) => (
              <Link key={d.slug} href={`/${d.slug}`}>{d.nav}</Link>
            ))}
          </div>
        </div>
        <p className="footer__text">
          &copy; {data.updated.slice(0, 4)} Narun Yadav · Last updated{" "}
          <time dateTime={modified}>{modified}</time> ·{" "}
          {!noindex && (<><a href={mdPath}>Markdown</a> · </>)}<a href="/llms.txt">llms.txt</a>
        </p>
      </footer>
      <StickyCTA />
    </div>
  );
};

export default Layout;
