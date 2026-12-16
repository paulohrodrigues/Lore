"""Run only in a fresh network-isolated synthetic export with optional dependencies."""

import json
import sys
import time
from pathlib import Path
from typing import ClassVar

import numpy as np

engine = sys.argv[1]
rows = json.loads(Path("mapping.json").read_text())
ids, texts = zip(*rows, strict=True)
documents = np.load("docs.npy")
questions = json.loads(Path("data.json").read_text())["questions"]
queries = np.load("queries.npy")
if documents.shape != (len(ids), 768) or queries.shape != (len(questions), 768):
    raise ValueError("Wrong matrix size")
start = time.perf_counter()
if engine == "chroma":
    import chromadb

    client = chromadb.PersistentClient(path="chroma")
    collection = client.create_collection("field", embedding_function=None)
    for i in range(0, len(ids), 500):
        collection.add(
            ids=list(ids[i : i + 500]),
            embeddings=documents[i : i + 500],
            documents=list(texts[i : i + 500]),
        )

    def search(i):
        return collection.query(query_embeddings=queries[i : i + 1], n_results=50)[
            "ids"
        ][0]

elif engine == "mem0":
    from mem0 import Memory

    class Lookup:
        vectors: ClassVar = {
            "add": dict(zip(texts, documents, strict=True)),
            "search": dict(zip(questions, queries, strict=True)),
        }

        def embed(self, text, memory_action):
            return self.vectors[memory_action][text].tolist()

    store = Memory.from_config(
        {
            "vector_store": {
                "provider": "qdrant",
                "config": {
                    "collection_name": "field",
                    "path": "qdrant",
                    "embedding_model_dims": 768,
                },
            },
            "history_db_path": "history.sqlite",
        }
    )
    store.embedding_model = Lookup()
    for i in range(0, len(texts), 100):
        store.add(
            [{"role": "user", "content": t} for t in texts[i : i + 100]],
            user_id="field",
            infer=False,
        )
    mapping = dict(zip(texts, ids, strict=True))

    def search(i):
        results = store.search(questions[i], filters={"user_id": "field"}, top_k=50)
        return [mapping[r["memory"]] for r in results["results"]]

else:
    raise ValueError(engine)

print("Build seconds", time.perf_counter() - start, flush=True)
rankings, times = [], []
for i in range(len(questions)):
    start = time.perf_counter()
    rankings.append(search(i))
    times.append(1000 * (time.perf_counter() - start))
print("Search ms p50 p95", np.percentile(times, [50, 95]))
with Path(engine + ".json").open("x") as out:
    json.dump(rankings, out)
