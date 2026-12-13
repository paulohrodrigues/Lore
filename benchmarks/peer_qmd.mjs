// Run next to a pinned @tobilu/qmd installation in the synthetic export directory.
import { createStore } from "@tobilu/qmd";
import fs from "node:fs";

const data = JSON.parse(fs.readFileSync("data.json", "utf8"));
const store = await createStore({
  dbPath: process.cwd() + "/index.sqlite",
  config: { collections: { commerce: { path: process.cwd() + "/notes", pattern: "**/*.md" } } },
});

const options = { collection: "commerce", limit: 50 };
async function search(mode, query) {
  switch (mode) {
    case "raw":
      return store.searchLex(query, options);
    case "entity":
      return store.searchLex(query.split(":")[0], options);
    case "dense":
      return store.searchVector(query, options);
    case "mixed":
      return store.search({
        ...options,
        queries: [{ type: "lex", query }, { type: "vec", query }],
        rerank: false,
      });
    case "full":
      return store.search({ query, collection: "commerce" });
    default:
      throw new Error(mode);
  }
}

try {
  console.log(await store.update());
  for (const mode of ["raw", "entity", "dense", "mixed", "full"]) {
    if (mode === "dense") console.log(await store.embed({ collection: "commerce" }));
    const ranks = [];
    const peaks = [];
    for (const [i, query] of data.questions.entries()) {
      if (mode === "full" && !data.sample.includes(i)) continue;
      const hits = await search(mode, query);
      if (mode === "dense") peaks.push(hits.slice(0, 2).map(r => r.score));
      ranks.push(hits.map(r => r.displayPath.split("/").pop().slice(0, -3)));
    }
    if (mode === "dense") fs.writeFileSync("peaks.json", JSON.stringify(peaks));
    fs.writeFileSync("qmd-" + mode + ".json", JSON.stringify(ranks));
  }
  const clauses = {};
  for (const query of data.questions) {
    for (const text of query.split(":")[1].split("?").map(t => t.trim()).filter(Boolean)) {
      const clause = text + "?";
      if (Object.hasOwn(clauses, clause)) continue;
      const hits = await store.searchVector(clause, { ...options, limit: 100 });
      clauses[clause] = hits.map(r => [r.displayPath.split("/").pop().slice(0, -3), r.score]);
    }
  }
  fs.writeFileSync("clauses.json", JSON.stringify(clauses));
} finally {
  await store.close();
}
