import { useState } from "react";

const COMMENT = /^(\s*)(#|\/\/|--)(?!!)/;

/** Code sample with a title bar and a copy button. Comment lines are dimmed; no other highlighting. */
const CodeBlock = ({ lang, title, text }: { lang: string; title: string; text: string }) => {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch { /* clipboard blocked: the text can still be selected */ }
  };
  return (
    <figure className="note-code">
      <figcaption>
        <span>{title || lang}</span>
        <button type="button" onClick={copy} aria-label={`Copy code: ${title || lang}`}>{copied ? "Copied" : "Copy"}</button>
      </figcaption>
      <pre tabIndex={0}><code>
        {text.split("\n").map((l, i) => <span key={i} className={lang !== "text" && COMMENT.test(l) ? "note-code__dim" : undefined}>{l + "\n"}</span>)}
      </code></pre>
    </figure>
  );
};

export default CodeBlock;
