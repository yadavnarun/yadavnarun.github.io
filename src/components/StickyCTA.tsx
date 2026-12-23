import { useEffect, useState } from "react";
import { meetUrl, bookCall, preloadBooking } from "../lib/track";

// Mobile-only bar: appears once the hero CTA has scrolled away, hides when the
// final CTA is on screen so there are never two buttons competing.
const StickyCTA = () => {
  const [show, setShow] = useState(false);

  useEffect(() => {
    const onScroll = () => {
      const final = document.getElementById("final-cta");
      const finalVisible = final ? final.getBoundingClientRect().top < window.innerHeight : false;
      setShow(window.scrollY > window.innerHeight * 0.8 && !finalVisible);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className={`sticky-cta ${show ? "sticky-cta--show" : ""}`} aria-hidden={!show}>
      <span className="sticky-cta__text">Free 30-min call</span>
      <a
        href={meetUrl("sticky")}
        target="_blank"
        rel="noopener noreferrer"
        className="sticky-cta__btn"
        tabIndex={show ? 0 : -1}
        onClick={(e) => bookCall(e, "sticky")}
                onMouseEnter={preloadBooking}
      >
        Book →
      </a>
    </div>
  );
};

export default StickyCTA;
