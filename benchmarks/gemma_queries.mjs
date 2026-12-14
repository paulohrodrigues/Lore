// Control for the effect of query formatting with a fixed document index.
import { pathToFileURL } from "node:url";
const { LlamaCpp, formatQueryForEmbedding } =
  await import(pathToFileURL(process.env.LORE_QMD_LLM).href);
const model = process.argv[2];
const llm = new LlamaCpp({ embedModel: model });
try {
  const output = [];
  for (const query of JSON.parse(await Bun.stdin.text())) {
    for (const text of [query, formatQueryForEmbedding(query, model)]) {
      output.push((await llm.embed(text)).embedding);
    }
  }
  await Bun.write(process.argv[3], JSON.stringify(output));
} finally {
  await llm.dispose();
}
