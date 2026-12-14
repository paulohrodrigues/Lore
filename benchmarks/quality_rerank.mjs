// Rerank the union of the two dense shortlists on the paired stress test.
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";

const { LlamaCpp } = await import(pathToFileURL(process.env.LORE_QMD_LLM).href);
const model = process.argv[2];
const checksum = createHash("sha256").update(await Bun.file(model).bytes()).digest("hex");
if (checksum !== "22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48") {
  throw new Error("Unexpected reranker");
}
const llm = new LlamaCpp({ rerankModel: model });
try {
  const scores = {};
  for (const [query, candidates] of Object.entries(await Bun.file(process.argv[3]).json())) {
    const docs = candidates.map((text, index) => ({ text, file: String(index) }));
    const output = await llm.rerank(query, docs);
    if (output.model === "fallback" || output.results.length !== docs.length) {
      throw new Error("Missing reranker output");
    }
    scores[query] = output.results.map(r => [candidates[r.index], r.score]);
    console.log(Object.keys(scores).length, docs.length);
  }
  await Bun.write(process.argv[4], JSON.stringify(scores));
} finally {
  await llm.dispose();
}
