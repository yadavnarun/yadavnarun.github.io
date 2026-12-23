import { capture } from "./posthog";

export const MEET_URL = "https://l.narun.in/meet";
export const EMAIL = "mail@narun.in";
export const RESUME_URL = "https://l.narun.in/resume";
export const GITHUB_URL = "https://github.com/yadavnarun";

export const meetUrl = (topic?: string | null) =>
  topic ? `${MEET_URL}?topic=${encodeURIComponent(topic)}` : MEET_URL;

// One event name for every conversion click, so the funnel is one query.
export const track = (event: string, props: Record<string, unknown> = {}) => {
  capture(event, props);
  try {
    (window as any).gtag?.("event", event, props);
  } catch {}
};

export const CAL_LINK = "narun/30min"; // what l.narun.in/meet redirects to

export const trackCta = (location: string, topic?: string | null) =>
  track("cta_clicked", { location, topic: topic || "general" });

// Funnel: cta_clicked → scheduler_opened → call_booked (PostHog + GA4).
// Cal.com's bookingSuccessfulV2 fires on a new booking that may still need
// confirmation, and its payload carries no attendee name or email (no PII).
let calReady: Promise<any> | null = null;
let calBlocked = false;
let ctx = { location: "unknown", topic: "general" };

// getCalApi resolves even when an ad blocker or network error stops embed.js,
// and the popup call then does nothing. Wait until the embed really registered.
const embedLoaded = () =>
  new Promise<void>((resolve, reject) => {
    const deadline = Date.now() + 5000;
    const poll = setInterval(() => {
      if (customElements.get("cal-modal-box")) {
        clearInterval(poll);
        resolve();
      } else if (Date.now() > deadline) fail();
    }, 50);
    const fail = () => {
      clearInterval(poll);
      calBlocked = true;
      reject(new Error("Cal.com embed did not load"));
    };
    document.querySelector('script[src*="cal.com/embed"]')?.addEventListener("error", fail);
  });

const loadCal = () => {
  if (!calReady) {
    calReady = import("@calcom/embed-react").then(async ({ getCalApi }) => {
      const cal = await getCalApi({ namespace: "meet" });
      await embedLoaded();
      cal("ui", { hideEventTypeDetails: false, layout: "month_view" });
      cal("on", {
        action: "bookingSuccessfulV2",
        callback: () => {
          track("call_booked", { ...ctx, source: "cal_embed" });
          try {
            (window as any).gtag?.("event", "generate_lead", { ...ctx });
          } catch {}
        },
      });
      return cal;
    });
    calReady.catch(() => (calReady = null));
  }
  return calReady;
};

/** Booking CTA click: track it, then open Cal.com in a popup. Plain link
 *  behaviour stays for modified clicks and whenever the embed fails to load. */
export const bookCall = (
  e: { preventDefault: () => void; metaKey?: boolean; ctrlKey?: boolean; shiftKey?: boolean; button?: number },
  location: string,
  topic?: string | null,
) => {
  trackCta(location, topic);
  if (e.metaKey || e.ctrlKey || e.shiftKey || (e.button ?? 0) !== 0) return;
  if (calBlocked) return; // the link itself opens the booking page
  e.preventDefault();
  ctx = { location, topic: topic || "general" };
  loadCal()
    .then((cal) => {
      cal("modal", { calLink: CAL_LINK });
      track("scheduler_opened", { ...ctx });
    })
    .catch(() => {
      track("scheduler_fallback", { ...ctx });
      window.location.href = meetUrl(topic);
    });
};

/** Warm the embed script on hover/focus so the popup opens instantly. */
export const preloadBooking = () => {
  loadCal().catch(() => {});
};
