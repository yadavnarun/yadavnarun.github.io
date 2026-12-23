import AnimateIn from "../components/AnimateIn";

const steps = [
  {
    title: "30-min call",
    desc: "You explain the problem. I tell you honestly whether I'm the right person and how I'd approach it.",
  },
  {
    title: "Written scope",
    desc: "What gets built, what doesn't, milestones, a timeline and a fixed price. No hourly meter.",
  },
  {
    title: "Build in the open",
    desc: "Working software every week, on your infra. You see progress, not status updates.",
  },
  {
    title: "Handover",
    desc: "You own the code, accounts and docs. Monitoring is in place so you know when something breaks.",
  },
];

const Process = () => (
  <section className="process" id="process">
    <div className="container">
      <AnimateIn className="process__header">
        <h2 className="process__title">How it works</h2>
      </AnimateIn>
      <ol className="process__list">
        {steps.map((s, i) => (
          <li key={s.title} style={{ display: "contents" }}><AnimateIn className="process__step">
            <span className="process__num">0{i + 1}</span>
            <h3 className="process__step-title">{s.title}</h3>
            <p className="process__step-desc">{s.desc}</p>
          </AnimateIn></li>
        ))}
      </ol>
    </div>
  </section>
);

export default Process;
