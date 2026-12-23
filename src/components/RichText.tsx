import { Fragment } from "react";
import Link from "next/link";

const PARTS = /(`[^`]+`|\[(?:`[^`]*`|[^\]])+\]\([^)\s]+\)|\*\*(?:`[^`]*`|[^*])+\*\*|\*(?=\S)[^*`]*[^*`\s]\*)/;

/** Text from the data files with inline Markdown: [label](href), **bold**, *italic* and `code`. They can be nested. */
const RichText = ({ children }: { children: string }) => (
  <>
    {children.split(PARTS).map((part, i) => {
      if (/^`[^`]+`$/.test(part)) return <code key={i}>{part.slice(1, -1)}</code>;
      const link = part.match(/^\[(.+)\]\(([^)\s]+)\)$/);
      if (link) {
        const label = <RichText>{link[1]}</RichText>;
        const href = link[2];
        // Pages use client-side navigation; files such as /notes/x.py are plain links.
        if (href.startsWith("/") && !/\.\w+$/.test(href)) return <Link key={i} href={href}>{label}</Link>;
        return <a key={i} href={href}>{label}</a>;
      }
      if (/^\*\*.+\*\*$/.test(part)) return <strong key={i}><RichText>{part.slice(2, -2)}</RichText></strong>;
      if (/^\*[^*].*\*$/.test(part)) return <em key={i}><RichText>{part.slice(1, -1)}</RichText></em>;
      return <Fragment key={i}>{part}</Fragment>;
    })}
  </>
);

export default RichText;
