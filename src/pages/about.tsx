import Link from "next/link";
import Layout from "../components/Layout";
import FinalCTA from "../container/FinalCTA";
import data, { breadcrumbLd, notes } from "../lib/seo";

// Entity page: one plain, factual description that search engines and AI
// assistants can quote. Keep it consistent with GitHub, LinkedIn and other bios.
const About = () => (
  <Layout
    title="About Narun Yadav | Founding Engineer Building AI Agents"
    description="I build AI agents that work outside the demo. Founding engineer at Rifa (100K+ AI calls a month) and Floworks (YC W23). Book a free 30-min call."
    path="/about"
    ogType="profile"
    pageType="ProfilePage"
    jsonLd={[
      breadcrumbLd([{ name: "Home", path: "/" }, { name: "About", path: "/about" }]),
    ]}
  >
    <section className="page-hero">
      <div className="container">
        <nav className="crumbs" aria-label="Breadcrumb"><Link href="/">Home</Link> / <span>About</span></nav>
        <h1 className="page-hero__title">Hey, I&apos;m Narun</h1>
        <p className="page-hero__answer">
          I build AI agents that work outside the demo. I was founding engineer at Rifa, where my voice agents take
          100K+ calls a month, and at Floworks (YC W23), where I built the function calling
          engine. Now I do the same for other teams: agents, automations, MVPs and the boring compliance stuff that
          unblocks enterprise deals.
        </p>
      </div>
    </section>
    <section className="page-section">
      <div className="container">
        <h2 className="page-section__title">Experience</h2>
        <ul className="page-list">
          <li><strong>Rifa, Founding Engineer.</strong> Voice and chat AI for debt collection: 100K+ calls and chats a month, $500K+ a month recovered, in-house ASR for 25K calls a day (human and AI), PCI DSS card capture. <Link href="/work/rifa-voice-ai">Case study</Link></li>
          <li><strong>Floworks (YC W23), Founding Engineer.</strong> Function calling engine (arXiv 2410.17950), WhatsApp platform with $250K in LOIs, autonomous cold email and LinkedIn agents. <Link href="/work/floworks-function-calling">Case study</Link></li>
        </ul>
      </div>
    </section>
    <section className="page-section page-section--alt">
      <div className="container">
        <h2 className="page-section__title">How I work</h2>
        <ul className="page-list">
          <li><strong>Problem first.</strong> 30-min call, free. You show me the work you want off your plate, I tell you straight if it&apos;s worth automating.</li>
          <li><strong>Right tool, not my favourite tool.</strong> If something off the shelf works, I wire it in. Custom only when it&apos;s actually needed.</li>
          <li><strong>Fixed price per milestone.</strong> Agreed upfront, in writing. You see working software every week, on your infra.</li>
          <li><strong>You own it.</strong> Code, accounts, monitoring, docs. All yours.</li>
        </ul>
        <p className="page-section__more"><Link href="/services">See the services</Link> or <Link href="/work">the case studies</Link>.</p>
      </div>
    </section>
    <section className="page-section">
      <div className="container">
        <h2 className="page-section__title">Open source and research</h2>
        <ul className="page-list">
          <li><a href="https://arxiv.org/abs/2410.17950">arXiv 2410.17950</a>: benchmarking a function calling framework against OpenAI and Anthropic.</li>
          <li><a href="https://github.com/yadavnarun/scrollback">Scrollback</a>: self-hosted AI summaries and recall for saved reels, podcasts and articles.</li>
          <li><a href="https://vellix.narun.in">Vellix</a>: Telegram agent that makes researched decks and documents.</li>
        </ul>
      </div>
    </section>
    <section className="page-section page-section--alt">
      <div className="container">
        <h2 className="page-section__title">Things I&apos;ve written up</h2>
        <ul className="page-list">
          {notes.slice(0, 8).map((n) => <li key={n.slug}><Link href={`/notes/${n.slug}`}>{n.name}</Link>: {n.short}</li>)}
          <li><Link href="/notes">All {notes.length} notes</Link></li>
        </ul>
      </div>
    </section>
    <section className="page-section">
      <div className="container">
        <h2 className="page-section__title">Elsewhere</h2>
        <ul className="page-list">
          {data.sameAs.map((u) => <li key={u}><a href={u} rel="me">{u.replace(/^https?:\/\/(www\.)?/, "")}</a></li>)}
        </ul>
      </div>
    </section>
    <FinalCTA />
  </Layout>
);
export default About;
