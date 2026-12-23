// Full article text. Import this only from getStaticProps or API routes: it is large.
import notesJson from "../data/notes.json";
import type { NoteCard } from "./seo";

export type NoteBlock = {
  p?: string;
  list?: string[];
  steps?: string[];
  table?: { caption: string; head: string[]; rows: string[][] };
  h3?: string;
  code?: { lang: string; title: string; text: string };
  /** ASCII diagram, drawn as is. */
  diagram?: { caption: string; text: string };
  bars?: { caption: string; rows: { label: string; value: number; note: string }[] };
};
/** Text fields use inline Markdown; render them with <RichText>. */
export interface Note extends NoteCard {
  metaTitle: string; metaDesc: string; published: string; answer: string;
  sections: { id: string; h: string; blocks: NoteBlock[] }[];
  faqs: { q: string; a: string }[];
  /** [name, url] */
  sources: string[][];
  related: string[];
}
export const fullNotes = notesJson as Note[];
