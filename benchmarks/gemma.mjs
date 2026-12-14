// Disposable synthetic benchmark only. Run inside a network-isolated unit.
import { writeSync } from "node:fs";
import { createInterface } from "node:readline";
import { pathToFileURL } from "node:url";
const { LlamaCpp, formatQueryForEmbedding, formatDocForEmbedding } =
  await import(pathToFileURL(process.env.LORE_QMD_LLM).href);
const model = process.argv[2];
const llm = new LlamaCpp({ embedModel: model });
try {
  for await (const line of createInterface({ input: process.stdin })) {
    const [documents, texts] = JSON.parse(line);
    const inputs = texts.map(text => documents
      ? formatDocForEmbedding("# —\n\n" + text + "\n", "—", model)
      : formatQueryForEmbedding(text, model));
    const results = await llm.embedBatch(inputs);
    const floats = new Float32Array(results.flatMap(r => r.embedding));
    const bytes = Buffer.from(Buffer.from(floats.buffer).toString("base64") + "\n");
    const deadline = Date.now() + 5000;
    for (let offset = 0; offset < bytes.length;) {
      try {
        offset += writeSync(1, bytes, offset, Math.min(4096, bytes.length - offset));
      } catch (err) {
        if (err.code !== "EAGAIN" || Date.now() >= deadline) throw err;
        await Bun.sleep(1);
      }
    }
  }
} finally {
  await llm.dispose();
}
