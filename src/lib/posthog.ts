import type { PostHog } from "posthog-js";

export const isLocalHost = () => ["localhost", "127.0.0.1"].includes(window.location.hostname);

const TOKEN = process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN;
let client: Promise<PostHog> | null = null;

/** PostHog is ~60 KB, so it loads after the page is ready instead of in the
 *  first bundle. Returns null when analytics is off (no token, or localhost). */
export const loadPostHog = () => {
  if (!TOKEN || isLocalHost()) return null;
  client ??= import("posthog-js").then(({ default: posthog }) => {
    posthog.init(TOKEN, {
      api_host: process.env.NEXT_PUBLIC_POSTHOG_HOST,
      defaults: "2026-01-30",
      // Session replay is on in PostHog. Skip the canvas: capturing the animated
      // background costs visitors GPU time and shows nothing useful.
      session_recording: { captureCanvas: { recordCanvas: false } },
      loaded: (ph) => {
        if (process.env.NODE_ENV === "development") ph.debug();
        // Tag sessions that came from an AI assistant (referrer or utm_source,
        // e.g. ChatGPT adds ?utm_source=chatgpt.com) so they can be filtered.
        const AI = /chatgpt\.com|chat\.openai\.com|perplexity\.ai|claude\.ai|gemini\.google\.com|copilot\.microsoft\.com|bing\.com\/chat|you\.com|phind\.com|meta\.ai|grok\.com|deepseek\.com/i;
        const utm = new URLSearchParams(window.location.search).get("utm_source") || "";
        const ref = document.referrer || "";
        const match = (utm.match(AI) || ref.match(AI))?.[0];
        if (match) {
          ph.register({ ai_referrer: match.toLowerCase() });
          ph.capture("ai_referral", { ai_referrer: match.toLowerCase(), referrer: ref, utm_source: utm });
        }
      },
    });
    return posthog;
  });
  return client;
};

/** Safe to call at any time: an early event waits for PostHog to load. */
export const capture = (event: string, props: Record<string, unknown>) => {
  loadPostHog()?.then((ph) => ph.capture(event, props)).catch(() => {});
};
