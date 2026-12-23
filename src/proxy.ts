// Logs AI crawler and agent visits to PostHog server-side. These bots don't
// run JavaScript, so the browser snippet never sees them. The matcher below
// only invokes this proxy for matching user agents, so normal visitors
// are untouched.
import { NextResponse, type NextRequest, type NextFetchEvent } from "next/server";
import mdTokens from "./data/md-tokens.json";

// Markdown content negotiation: "Accept: text/markdown" on any page returns
// its generated Markdown twin (public/**.md) with a token estimate header.
function markdownFor(req: NextRequest) {
  const accept = req.headers.get("accept") || "";
  if (!/text\/markdown/i.test(accept)) return null;
  const path = req.nextUrl.pathname.replace(/\/$/, "") || "/";
  const tokens = (mdTokens as Record<string, number>)[path];
  if (tokens === undefined) return null;
  const url = req.nextUrl.clone();
  url.pathname = path === "/" ? "/index.md" : `${path}.md`;
  const res = NextResponse.rewrite(url);
  res.headers.set("content-type", "text/markdown; charset=utf-8");
  res.headers.set("x-markdown-tokens", String(tokens));
  res.headers.set("vary", "Accept");
  return res;
}

const BOTS: [RegExp, string, string][] = [
  [/GPTBot/i, "GPTBot", "OpenAI"],
  [/OAI-SearchBot/i, "OAI-SearchBot", "OpenAI"],
  [/ChatGPT-User/i, "ChatGPT-User", "OpenAI"],
  [/ClaudeBot/i, "ClaudeBot", "Anthropic"],
  [/Claude-SearchBot/i, "Claude-SearchBot", "Anthropic"],
  [/Claude-User/i, "Claude-User", "Anthropic"],
  [/PerplexityBot/i, "PerplexityBot", "Perplexity"],
  [/Perplexity-User/i, "Perplexity-User", "Perplexity"],
  [/Google-Extended|GoogleOther|Google-CloudVertexBot/i, "Google-AI", "Google"],
  [/Googlebot/i, "Googlebot", "Google"],
  [/bingbot/i, "Bingbot", "Microsoft"],
  [/Applebot/i, "Applebot", "Apple"],
  [/meta-externalagent|FacebookBot/i, "Meta-AI", "Meta"],
  [/DuckAssistBot/i, "DuckAssistBot", "DuckDuckGo"],
  [/MistralAI-User/i, "MistralAI-User", "Mistral"],
  [/Amazonbot/i, "Amazonbot", "Amazon"],
  [/CCBot/i, "CCBot", "Common Crawl"],
  [/YouBot/i, "YouBot", "You.com"],
  [/cohere-ai/i, "cohere-ai", "Cohere"],
];

export function proxy(req: NextRequest, ev: NextFetchEvent) {
  const ua = req.headers.get("user-agent") || "";
  const hit = BOTS.find(([re]) => re.test(ua));
  const token = process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN;
  if (hit && token) {
    const host = process.env.NEXT_PUBLIC_POSTHOG_HOST || "https://us.i.posthog.com";
    ev.waitUntil(
      fetch(`${host}/i/v0/e/`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          api_key: token,
          event: "ai_crawler_visit",
          distinct_id: `bot:${hit[1]}`,
          properties: {
            bot: hit[1],
            bot_owner: hit[2],
            path: req.nextUrl.pathname,
            user_agent: ua.slice(0, 300),
            accept: req.headers.get("accept")?.slice(0, 100),
            $process_person_profile: false,
          },
        }),
      }).catch(() => {})
    );
  }
  return markdownFor(req) || NextResponse.next();
}

// Next reads `config` at build time, so every value must be a plain string.
// JS regex (no inline flags): user agents use these exact casings.
export const config = {
  matcher: [
    {
      source: "/((?!_next|api|.*\\..*).*)",
      has: [{ type: "header", key: "accept", value: ".*text/markdown.*" }],
    },
    {
      source: "/((?!_next/static|_next/image|favicon.ico|icon.svg|apple-touch-icon.png|og.png).*)",
      has: [{ type: "header", key: "user-agent", value: ".*(GPTBot|OAI-SearchBot|ChatGPT-User|ClaudeBot|Claude-SearchBot|Claude-User|PerplexityBot|Perplexity-User|Google-Extended|GoogleOther|Google-CloudVertexBot|Googlebot|bingbot|Applebot|meta-externalagent|FacebookBot|DuckAssistBot|MistralAI-User|Amazonbot|CCBot|YouBot|cohere-ai).*" }],
    },
  ],
};
