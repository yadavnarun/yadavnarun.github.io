import Link from "next/link";
import HubPage from "../../components/HubPage";
import data from "../../lib/seo";

const Industries = () => (
  <HubPage
    title="Industries: AI Agents Built for Production | Narun Yadav"
    description="Industry-specific AI agents built from production experience, starting with voice AI for debt collection at 100K+ calls a month."
    path="/industries"
    crumb="Industries"
    h1="AI agents by industry"
    intro="Only industries where I've shipped production systems, not ones I could write a landing page about."
    items={data.industries.map((s) => ({ path: `/industries/${s.slug}`, name: s.name, short: s.short }))}
  >
    <section className="page-section page-section--alt note">
      <div className="container">
        <h2 className="page-section__title">Why there&apos;s only one</h2>
        <p className="page-section__p">
          Debt collection is the one I&apos;ve taken all the way: 100K+ calls and chats a month, real money, real
          regulators. The <Link href="/work/rifa-voice-ai">Rifa case study</Link> has the numbers, and
          my <Link href="/notes/ai-debt-collection-call-rules">notes on the calling rules</Link> cover the US and India.
        </p>
      </div>
    </section>
    <section className="page-section note">
      <div className="container">
        <h2 className="page-section__title">Not in collections?</h2>
        <p className="page-section__p">
          Collections is a hard version of problems lots of businesses have. If you recognise two of these, the same
          building blocks will probably work for you.
        </p>
        <ul className="page-list">
          <li><strong>Lots of phone calls.</strong> Bookings, reminders, support lines: <Link href="/services/voice-ai-agents">voice AI agents</Link>.</li>
          <li><strong>Payments or personal data on those calls.</strong> <Link href="/services/pci-dss-soc2-compliance">PCI DSS and SOC2 engineering</Link>, plus <Link href="/notes/ai-voice-agent-card-payments">how to keep card numbers away from the LLM</Link>.</li>
          <li><strong>Customers who&apos;d rather text.</strong> <Link href="/services/whatsapp-telegram-bots">WhatsApp and Telegram bots</Link> that look things up and finish the task.</li>
          <li><strong>Follow-ups nobody gets to.</strong> <Link href="/services/ai-sales-outreach-agents">Outreach agents</Link> and <Link href="/services/ai-automation">automations</Link> on the tools you already use.</li>
        </ul>
      </div>
    </section>
  </HubPage>
);
export default Industries;
