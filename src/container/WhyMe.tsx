import Link from "next/link";
import { HiArrowRight } from "react-icons/hi";
import AnimateIn from "../components/AnimateIn";
import { meetUrl, bookCall, preloadBooking } from "../lib/track";
import data from "../data/site.json";

// Who the buyer hires and why. Facts only; every line
// is backed by the case studies, FAQ or process on this site.
const points = [
  {
    title: "No handoffs",
    desc: "The guy on the first call is the guy writing the code and shipping it. No account managers, no junior team.",
  },
  {
    title: "Problem first, tools second",
    desc: "If an off-the-shelf tool does the job, I'll set it up and wire it in. I only build custom when speed, cost or your stack needs it.",
  },
  {
    title: "Plugs into your stack",
    desc: "Your CRM, phone lines, WhatsApp, internal tools. The agent does the actual work instead of sitting in a demo.",
  },
  {
    title: "Doesn't fall over",
    desc: "Evals to pick the model, monitoring so you know when something breaks, docs so your team can run it.",
  },
];

const WhyMe = () => (
  <section className="why" id="why">
    <div className="container why__grid">
      <AnimateIn className="why__intro">
        {data.photo && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={data.photo} alt="Narun Yadav" width={120} height={120} className="why__photo" loading="lazy" />
        )}
        <h2 className="why__title">You get me, not an agency</h2>
        <p className="why__lead">
          I&apos;m Narun. Founding engineer at two AI startups. At Rifa my voice agents take 100K+ calls a month. At
          Floworks (YC W23) I built the function calling engine, and the paper is on arXiv. Now I build the same
          stuff for you, wired into the tools you already use.
        </p>
        <div className="why__actions">
          <a
            href={meetUrl("why")}
            target="_blank"
            rel="noopener noreferrer"
            className="hero__cta"
            onClick={(e) => bookCall(e, "why")}
            onMouseEnter={preloadBooking}
          >
            Book a free 30-min call <HiArrowRight />
          </a>
          <Link href="/about" className="hero__secondary">More about me</Link>
        </div>
      </AnimateIn>
      <ul className="why__list">
        {points.map((p) => (
          <li key={p.title} style={{ display: "contents" }}>
            <AnimateIn className="why__point">
              <h3 className="why__point-title">{p.title}</h3>
              <p className="why__point-desc">{p.desc}</p>
            </AnimateIn>
          </li>
        ))}
      </ul>
    </div>
  </section>
);

export default WhyMe;
