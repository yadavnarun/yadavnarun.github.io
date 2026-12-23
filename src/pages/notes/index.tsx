import HubPage from "../../components/HubPage";
import { notes, type NoteCard } from "../../lib/seo";

const item = (n: NoteCard) => ({ path: `/notes/${n.slug}`, name: n.h1, short: n.short, cta: `${n.kind} · ${n.minutes} min →` });
const group = (g: NoteCard["group"]) => notes.filter((n) => n.group === g).map(item);

const Notes = () => (
  <HubPage
    title="AI Engineering Notes: Agents, Evals, Latency | Narun"
    description="Deep write-ups on agent pipelines, eval sample sizes, LLM failover, voice latency and search, each with scripts you can run and the numbers I got."
    path="/notes"
    crumb="Notes"
    h1="Things I broke, measured and fixed"
    intro="Long write-ups on agent pipelines, evals, latency, search and slow code. Each one comes with scripts you can run, the numbers I got, and the parts I got wrong."
    items={notes.map(item)}
    groups={[
      { h: "Engineering", p: "Methods, experiments and debugging. Most have a script you can run in under a minute.", items: group("Engineering") },
      { h: "Reference", p: "Rules and checklists I keep coming back to, with official sources.", items: group("Reference") },
    ]}
  />
);
export default Notes;
