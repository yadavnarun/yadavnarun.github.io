import Link from "next/link";
import HubPage from "../../components/HubPage";
import data from "../../lib/seo";

const Work = () => (
  <HubPage
    title="Case Studies: Voice AI & AI Agents | Narun Yadav"
    description="Rifa voice AI at 100K+ calls a month and $500K+ a month recovered; Floworks (YC W23) function calling engine, WhatsApp platform and outreach agents."
    path="/work"
    crumb="Work"
    h1="AI agent and voice AI case studies"
    intro="Systems I built as a founding engineer, with the numbers they run at today."
    items={data.work.map((w) => ({ path: `/work/${w.slug}`, name: w.name, short: w.answer }))}
  >
    <section className="page-section page-section--alt note">
      <div className="container">
        <h2 className="page-section__title">Things you can check yourself</h2>
        <p className="page-section__p">Case studies are easy to dress up. These are public, so go poke at them.</p>
        <ul className="page-list">
          <li><strong><a href="https://arxiv.org/abs/2410.17950">The function calling paper</a>.</strong> The engine I built at Floworks, with the full benchmark.</li>
          <li><strong><a href="https://vellix.narun.in">Vellix</a>.</strong> A live Telegram agent that researches a topic and sends back a deck or document with sources.</li>
          <li><strong><a href="https://github.com/yadavnarun/scrollback">Scrollback</a>.</strong> Open-source app that turns saved reels, podcasts and articles into answers you can search.</li>
          <li><strong><Link href="/notes/ai-agent-test-cases">The test-case experiment</Link>.</strong> 10,042 public chats, three ways to pick tests, and the script to rerun it.</li>
        </ul>
      </div>
    </section>
    <section className="page-section note">
      <div className="container">
        <h2 className="page-section__title">What I did and what the team did</h2>
        <p className="page-section__p">
          I was a founding engineer at both companies, so the business results belong to the whole team. Each case study
          lists the parts I built. Ask me about any of them on a call and I&apos;ll walk you through how it works.
        </p>
      </div>
    </section>
  </HubPage>
);
export default Work;
