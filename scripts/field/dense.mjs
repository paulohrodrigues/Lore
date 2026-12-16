// Use the pinned QMD SDK inside a disposable network-isolated synthetic export.
import { createStore } from "@tobilu/qmd";
import fs from "node:fs";

const data = JSON.parse(fs.readFileSync("data.json", "utf8"));
const store = await createStore({
  dbPath: process.cwd() + "/index.sqlite",
  config: { collections: { commerce: { path: process.cwd() + "/notes", pattern: "**/*.md" } } },
});
try {
  console.log(await store.update());
  console.log(await store.embed({ collection: "commerce" }));
  const ranks = [];
  for (const question of data.questions) {
    const results = await store.searchVector(question, { limit: 50, collection: "commerce" });
    ranks.push(results.map(hit => hit.displayPath.split("/").pop().slice(0, -3)));
  }
  fs.writeFileSync("qmd-dense.json", JSON.stringify(ranks), { flag: "wx" });
} finally {
  await store.close();
}
