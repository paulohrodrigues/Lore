// Run in a disposable directory with @tobilu/qmd 2.9.0 and the exported synthetic notes.
import { createStore } from "@tobilu/qmd";
import fs from "node:fs";
const questions = JSON.parse(fs.readFileSync("cases.json", "utf8"));
const store = await createStore({
  dbPath: process.cwd() + "/index.sqlite",
  config: { collections: { shop: { path: process.cwd() + "/notes", pattern: "**/*.md" } } },
});
try {
  await store.update();
  await store.embed({collection:"shop"});
  for (const method of ["searchLex", "searchVector"]) {
    const counts = {};
    const elapsed = [];
    for (const [language, query, target] of questions) {
      const start = performance.now();
      const results = await store[method](query, {collection:"shop", limit:3});
      elapsed.push(performance.now() - start);
      const ids = results.slice(0,3).map(r => r.displayPath.split("/").pop().slice(0,-3));
      const key = language + (target === null ? "_false" : "_hit");
      const row = counts[key] ??= [0,0,0];
      row[0] += Number(target === null ? ids.length > 0 : ids.includes(String(target)));
      row[1]++;
      row[2] += ids.length;
    }
    elapsed.sort((a,b) => a-b);
    console.log(JSON.stringify({method,counts,median_ms:elapsed[Math.floor(elapsed.length/2)],
      p95_ms:elapsed[Math.floor(elapsed.length*0.95)],rss_kib:process.resourceUsage().maxRSS}));
  }
} finally {
  await store.close();
}
