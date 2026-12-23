import { Html, Head, Main, NextScript } from "next/document";
import { themes } from "../lib/themes";

// Runs before the first paint. The CSS defaults are dark, so without this,
// light-mode visitors saw a dark flash until React mounted.
// Keep the storage key and logic in step with _app.tsx.
const themeScript = `(function(){try{
var m=localStorage.getItem("narun-mode");
if(m!=="light"&&m!=="dark")m=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";
if(m==="light"){var v=${JSON.stringify(themes[0].light)},s=document.documentElement.style;for(var k in v)s.setProperty(k,v[k])}
document.body.className="${themes[0].className} mode-"+m;
}catch(e){}})()`;

export default function Document() {
  return (
    <Html lang="en">
      <Head />
      <body>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
        <Main />
        <NextScript />
      </body>
    </Html>
  );
}
