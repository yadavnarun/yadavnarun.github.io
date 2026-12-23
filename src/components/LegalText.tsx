import { Fragment } from "react";
import Link from "next/link";

/** Plain text from legal.json with [label](href) links. */
const LegalText = ({ children }: { children: string }) => (
  <>
    {children.split(/(\[[^\]]+\]\([^)]+\))/).map((part, i) => {
      const link = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
      if (!link) return <Fragment key={i}>{part}</Fragment>;
      return link[2].startsWith("/")
        ? <Link key={i} href={link[2]}>{link[1]}</Link>
        : <a key={i} href={link[2]}>{link[1]}</a>;
    })}
  </>
);

export default LegalText;
