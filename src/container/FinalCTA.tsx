import { useState, useSyncExternalStore } from "react";
import { HiArrowRight } from "react-icons/hi";
import AnimateIn from "../components/AnimateIn";
import { EMAIL, RESUME_URL, GITHUB_URL, meetUrl, track, bookCall, preloadBooking } from "../lib/track";

// ?topic= is only known in the browser; the server renders without it.
const subscribe = () => () => {};
const readTopic = () => new URLSearchParams(window.location.search).get("topic");

const FinalCTA = () => {
  const topic = useSyncExternalStore(subscribe, readTopic, () => null);
  const [copied, setCopied] = useState(false);

  const copyEmail = (e: React.MouseEvent) => {
    e.preventDefault();
    track("email_copy");
    // No clipboard access (blocked, or an in-app browser): open the mail app instead.
    const openMail = () => { window.location.href = `mailto:${EMAIL}`; };
    if (!navigator.clipboard) return openMail();
    navigator.clipboard.writeText(EMAIL).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }, openMail);
  };

  return (
    <section className="final-cta" id="final-cta">
      <AnimateIn className="final-cta__container">
        <p className="final-cta__label">Free 30-min call</p>
        <h2 className="final-cta__title">
          Tell me what&apos;s eating your team&apos;s time
        </h2>

        <div className="final-cta__availability">
          <span className="final-cta__availability-dot" />
          <span>Currently taking new projects</span>
        </div>

        <a
          href={meetUrl(topic || "final")}
          target="_blank"
          rel="noopener noreferrer"
          className="final-cta__button"
          onClick={(e) => bookCall(e, "final", topic)}
                onMouseEnter={preloadBooking}
        >
          Book the call
          <HiArrowRight />
        </a>

        <p className="final-cta__subtext">
          No pitch. You get: your problem, my take, and whether I can help.
          <br />
          If I&apos;m not the right fit, I&apos;ll say so on the call.
        </p>

        <p className="final-cta__email">
          Or email:{" "}
          <a href={`mailto:${EMAIL}`} onClick={copyEmail}>
            {copied ? "copied!" : EMAIL}
          </a>
          {" "}·{" "}
          <a href={RESUME_URL} target="_blank" rel="noopener noreferrer" onClick={() => track("resume_click", { location: "final" })}>
            Resume
          </a>
          {" "}·{" "}
          <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer">
            GitHub
          </a>
        </p>
      </AnimateIn>
    </section>
  );
};

export default FinalCTA;
