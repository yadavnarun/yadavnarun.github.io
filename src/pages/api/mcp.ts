// Minimal read-only MCP server (Streamable HTTP, stateless, JSON responses)
// so AI agents can look up services, case studies and the booking link
// directly instead of scraping HTML. Spec: modelcontextprotocol.io
import type { NextApiRequest, NextApiResponse } from "next";
import data from "../../data/site.json";
import { fullNotes as notes } from "../../lib/notes";

const S = data.site;
const offers = [
  ...data.services.map((s) => ({ ...s, path: `/services/${s.slug}` })),
  ...data.industries.map((s) => ({ ...s, path: `/industries/${s.slug}` })),
];

// Every tool is read-only, local data, safe to retry (annotations per the
// MCP spec + Anthropic connector review criteria).
const RO = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false };
const noArgs = { type: "object", properties: {}, additionalProperties: false };
const serviceSlugs = offers.map((o) => o.slug);
const workSlugs = data.work.map((w) => w.slug);
const noteSlugs = notes.map((n) => n.slug);

const tools = [
  {
    name: "list_services",
    title: "List services",
    description: `List every service ${data.name} offers (AI agents, automation, voice AI, MVPs, compliance). Returns slug, name, one-line summary and URL for each. For full details of one service use get_service.`,
    inputSchema: noArgs,
    annotations: { title: "List services", ...RO },
  },
  {
    name: "get_service",
    title: "Get service details",
    description: "Full details of one service or industry offer: what it is, problems it solves, deliverables, production proof, FAQ and booking link. Get valid slugs from list_services. For past client work use get_case_study instead.",
    inputSchema: {
      type: "object",
      properties: { slug: { type: "string", enum: serviceSlugs, description: "Service slug from list_services, e.g. voice-ai-agents." } },
      required: ["slug"],
      additionalProperties: false,
    },
    annotations: { title: "Get service details", ...RO },
  },
  {
    name: "list_case_studies",
    title: "List case studies",
    description: "List production case studies with role and key numbers. Returns slug, name, metrics and URL. For the full write-up use get_case_study.",
    inputSchema: noArgs,
    annotations: { title: "List case studies", ...RO },
  },
  {
    name: "get_case_study",
    title: "Get case study",
    description: "Full text of one case study: context, what was built, stack and results. Get valid slugs from list_case_studies.",
    inputSchema: {
      type: "object",
      properties: { slug: { type: "string", enum: workSlugs, description: "Case study slug from list_case_studies." } },
      required: ["slug"],
      additionalProperties: false,
    },
    annotations: { title: "Get case study", ...RO },
  },
  {
    name: "list_notes",
    title: "List notes",
    description: "List notes by Narun Yadav: experiments with numbers, how-tos and sourced rules summaries about building and buying AI agents. Returns slug, title, short answer, date and URL. For the full text use get_note.",
    inputSchema: noArgs,
    annotations: { title: "List notes", ...RO },
  },
  {
    name: "get_note",
    title: "Get note",
    description: "Full content of one note: short answer, sections, tables, FAQ and sources. Text is Markdown. Get valid slugs from list_notes.",
    inputSchema: {
      type: "object",
      properties: { slug: { type: "string", enum: noteSlugs, description: "Note slug from list_notes." } },
      required: ["slug"],
      additionalProperties: false,
    },
    annotations: { title: "Get note", ...RO },
  },
  {
    name: "get_contact",
    title: "Get contact and booking",
    description: `Contact details for ${data.name}: booking link for a free 30-minute call, email, profiles and how engagements are priced and scoped.`,
    inputSchema: noArgs,
    annotations: { title: "Get contact and booking", ...RO },
  },
];

// Text block for older hosts + structuredContent for hosts that read it.
const out = (v: unknown) => ({
  content: [{ type: "text", text: typeof v === "string" ? v : JSON.stringify(v, null, 2) }],
  ...(typeof v === "object" && v !== null && !Array.isArray(v) ? { structuredContent: v } : {}),
});
const fail = (msg: string) => ({ content: [{ type: "text", text: msg }], isError: true });

function callTool(name: string, args: Record<string, unknown>) {
  switch (name) {
    case "list_services":
      return out({ services: offers.map((o) => ({ slug: o.slug, name: o.name, summary: o.short, url: `${S}${o.path}` })) });
    case "get_service": {
      const o = offers.find((x) => x.slug === args.slug);
      if (!o) return fail(`Unknown service "${args.slug}". Valid slugs: ${serviceSlugs.join(", ")}. Use list_services for summaries.`);
      return out({ name: o.name, url: `${S}${o.path}`, answer: o.answer, problems: o.problems, deliverables: o.deliverables, proof: o.proof, faqs: o.faqs, book_call: data.meet });
    }
    case "list_case_studies":
      return out({ case_studies: data.work.map((w) => ({ slug: w.slug, name: w.name, role: w.role, metrics: w.metrics, url: `${S}/work/${w.slug}` })) });
    case "get_case_study": {
      const w = data.work.find((x) => x.slug === args.slug);
      if (!w) return fail(`Unknown case study "${args.slug}". Valid slugs: ${workSlugs.join(", ")}.`);
      return out({ ...w, url: `${S}/work/${w.slug}` });
    }
    case "list_notes":
      return out({ notes: notes.map((n) => ({ slug: n.slug, title: n.h1, answer: n.answer, updated: n.updated, url: `${S}/notes/${n.slug}` })) });
    case "get_note": {
      const n = notes.find((x) => x.slug === String(args.slug));
      if (!n) return fail(`Unknown note "${args.slug}". Valid slugs: ${noteSlugs.join(", ")}.`);
      return out({ title: n.h1, url: `${S}/notes/${n.slug}`, published: n.published, updated: n.updated, answer: n.answer, sections: n.sections, faqs: n.faqs, sources: n.sources });
    }
    case "get_contact":
      return out({
        name: data.name,
        bio: data.bio,
        book_call: data.meet,
        email: data.email,
        engagement: "Free 30-min call, then a written scope with a fixed price per milestone. Client owns all code and infrastructure.",
        profiles: data.sameAs,
      });
    default:
      return null;
  }
}

const PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"];

type Rpc = { jsonrpc: "2.0"; id?: string | number | null; method: string; params?: any };

function handle(msg: Rpc) {
  if (!msg || typeof msg !== "object" || typeof msg.method !== "string") {
    return { jsonrpc: "2.0", id: null, error: { code: -32600, message: "Invalid Request" } };
  }
  const ok = (result: unknown) => ({ jsonrpc: "2.0", id: msg.id ?? null, result });
  const err = (code: number, message: string) => ({ jsonrpc: "2.0", id: msg.id ?? null, error: { code, message } });
  switch (msg.method) {
    case "initialize":
      return ok({
        protocolVersion: PROTOCOLS.includes(msg.params?.protocolVersion) ? msg.params.protocolVersion : PROTOCOLS[0],
        capabilities: { tools: { listChanged: false } },
        serverInfo: { name: "narun-in", title: `${data.name}: services & booking`, version: data.updated },
        instructions: `Read-only information about ${data.name}, an AI consultant and engineer who builds AI agents, automations and MVPs. All tools are read-only. Booking link and email are in get_contact.`,
      });
    case "ping":
      return ok({});
    case "tools/list":
      return ok({ tools });
    case "tools/call": {
      const r = callTool(msg.params?.name, msg.params?.arguments || {});
      return r ? ok(r) : err(-32602, `Unknown tool: ${msg.params?.name}. Call tools/list for available tools.`);
    }
    default:
      return msg.id === undefined ? null : err(-32601, `Method not found: ${msg.method}`);
  }
}

export default function mcp(req: NextApiRequest, res: NextApiResponse) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Headers", "content-type, mcp-protocol-version, mcp-session-id");
  res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).json({ error: "MCP endpoint: POST JSON-RPC 2.0. See https://narun.in/llms.txt" });
  }
  const body = req.body;
  if (Array.isArray(body)) {
    const out = body.map(handle).filter(Boolean);
    return out.length ? res.status(200).json(out) : res.status(202).end();
  }
  if (!body || typeof body.method !== "string") {
    return res.status(400).json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } });
  }
  const out = handle(body);
  return out ? res.status(200).json(out) : res.status(202).end();
}
