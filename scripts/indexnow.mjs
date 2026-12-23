// Tell IndexNow engines (Bing, Yandex, Seznam, Naver; shared via
// api.indexnow.org) which URLs changed. Run AFTER a deploy is live:
//   npm run indexnow            -> every URL in the sitemap
//   npm run indexnow -- /about  -> just these paths
// The key file public/f0ae318d63f7825b07d9fb8ad5741638.txt proves ownership. Spec: https://www.indexnow.org/documentation
import { readFileSync } from "node:fs";

const HOST = "narun.in";
const KEY = "f0ae318d63f7825b07d9fb8ad5741638";
const args = process.argv.slice(2);
const urls = args.length
  ? args.map((p) => `https://${HOST}${p.startsWith("/") ? p : "/" + p}`)
  : [...readFileSync(new URL("../public/sitemap.xml", import.meta.url), "utf8").matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);

const keyCheck = await fetch(`https://${HOST}/${KEY}.txt`);
if (!keyCheck.ok || (await keyCheck.text()).trim() !== KEY) {
  console.error("Key file is not live yet; deploy first. Nothing submitted.");
  process.exit(1);
}
const res = await fetch("https://api.indexnow.org/indexnow", {
  method: "POST",
  headers: { "content-type": "application/json; charset=utf-8" },
  body: JSON.stringify({ host: HOST, key: KEY, keyLocation: `https://${HOST}/${KEY}.txt`, urlList: urls }),
});
console.log(`IndexNow: HTTP ${res.status} for ${urls.length} URLs`);
if (res.status >= 400) process.exit(1);
