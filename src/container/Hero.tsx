import TerminalText from "../components/TerminalText";
import { HiArrowRight } from "react-icons/hi";
import { meetUrl, bookCall, preloadBooking } from "../lib/track";
import data from "../data/site.json";

const Hero = () => {
  return (
    <section className="hero" id="home">
      <div className="hero__content hero__content--animate">
        {/* Set "photo" in site.json (e.g. "/narun.jpg" in public/) to show a headshot:
            people want to see who they'd work with. */}
        {data.photo && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={data.photo} alt="Narun Yadav" width={88} height={88} className="hero__photo" />
        )}
        <p className="hero__prompt hero__prompt--animate">
          {">"} narun@console:~$
        </p>

        <p className="hero__title">
          <TerminalText
            text="I turn demos into production."
            speed={35}
            delay={300}
            showCursor={true}
          />
        </p>

        <div className="hero__subtitle hero__subtitle--animate">
          <h1 className="hero__hook">
            I build AI agents, voice bots and automations that actually ship.
          </h1>
          <p className="hero__proof">
            Founding engineer at Rifa and Floworks (YC W23). My agents take 100K+
            calls a month and recover $500K+ a month. Research on arXiv.
          </p>
        </div>

        <div className="hero__actions hero__cta--animate">
          <a
            href={meetUrl("hero")}
            target="_blank"
            rel="noopener noreferrer"
            className="hero__cta"
            onClick={(e) => bookCall(e, "hero")}
                onMouseEnter={preloadBooking}
          >
            Book a free 30-min call
            <HiArrowRight />
          </a>
          <a href="#built" className="hero__secondary">
            See what I&apos;ve shipped ↓
          </a>
        </div>
        <p className="hero__reassure hero__cta--animate">
          Free. No pitch deck. You leave with a plan either way.
        </p>
      </div>
    </section>
  );
};

export default Hero;
