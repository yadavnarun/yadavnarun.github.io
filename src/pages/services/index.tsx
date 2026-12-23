import HubPage from "../../components/HubPage";
import data from "../../lib/seo";

const Services = () => (
  <HubPage
    title="Services: AI Agents, Automation & MVPs | Narun Yadav"
    description="AI automation, voice agents, outreach agents, WhatsApp bots, LLM apps, MVPs, PCI DSS/SOC2 engineering and architecture reviews. Fixed scope."
    path="/services"
    crumb="Services"
    h1="AI agent, automation and MVP development services"
    intro="I take on the hard AI and infrastructure pieces end to end, with a fixed scope and price per milestone. Pick the closest match, or book a call and describe the problem."
    items={[
      ...data.services.map((s) => ({ path: `/services/${s.slug}`, name: s.name, short: s.short })),
      ...data.industries.map((s) => ({ path: `/industries/${s.slug}`, name: s.name, short: s.short })),
    ]}
  />
);
export default Services;
