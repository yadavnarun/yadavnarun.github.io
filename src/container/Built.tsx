import AnimateIn from "../components/AnimateIn";
import { track } from "../lib/track";

const projects = [
  {
    name: "Vellix",
    kind: "AI agent · Telegram",
    desc: "Type a topic in Telegram, get back a researched slide deck or document with sources cited. Each user gets their own sandboxed agent.",
    href: "https://vellix.narun.in",
    link: "vellix.narun.in",
  },
  {
    name: "Scrollback",
    kind: "LLM app · Open source",
    desc: "Share a reel, podcast or article and get the key points and cited answers you can search later. Self-hosted, bring your own model.",
    href: "https://github.com/yadavnarun/scrollback",
    link: "github.com/…/scrollback",
  },
  {
    name: "Function calling engine",
    kind: "Paper · arXiv 2410.17950",
    desc: "The tool-calling engine I built at Floworks, benchmarked against OpenAI and Anthropic function calling.",
    href: "https://arxiv.org/abs/2410.17950",
    link: "arxiv.org/abs/2410.17950",
  },
];

const Built = () => (
  <section className="built" id="built">
    <div className="container">
      <AnimateIn className="built__header">
        <h2 className="built__title">Shipped in public</h2>
        <p className="built__sub">
          A live agent, open code and a published paper.
        </p>
      </AnimateIn>

      <div className="built__grid">
        {projects.map((p) => (
          <AnimateIn key={p.name} className="built__card">
            <p className="built__kind">{p.kind}</p>
            <h3 className="built__name">{p.name}</h3>
            <p className="built__desc">{p.desc}</p>
            <a
              href={p.href}
              target="_blank"
              rel="noopener noreferrer"
              className="built__link"
              onClick={() => track("project_click", { project: p.name })}
            >
              {p.link} ↗
            </a>
          </AnimateIn>
        ))}
      </div>
    </div>
  </section>
);

export default Built;
