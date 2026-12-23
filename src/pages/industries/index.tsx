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
  />
);
export default Industries;
