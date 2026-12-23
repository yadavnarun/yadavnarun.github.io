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
  />
);
export default Work;
