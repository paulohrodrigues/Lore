"""In-memory ranking sensitivity, without hook timing or re-embedding duplicate texts."""

import json
import re
import sqlite3
import sys
from pathlib import Path

import chromadb
import numpy as np

from benchmarks.field_hook import select
from benchmarks.field_volume import volume
from benchmarks.rank_tools import fuse, mmr

size = int(sys.argv[1])
project = volume(size)
mapping = json.loads(Path("mapping.json").read_text())
encoded = {text: v for (_, text), v in zip(mapping, np.load("docs.npy"), strict=True)}
texts = {project.uid(n.key): n.text for n in project.notes if n.state == "shared"}
ids = list(texts)
vectors = np.stack([encoded[text] for text in texts.values()])
queries = np.load("queries.npy")
if [q.prompt for q in project.questions] != json.loads(Path("data.json").read_text())[
    "questions"
]:
    raise ValueError("Query mismatch")
collapse = sys.argv[2:] == ["--collapse"]
client = chromadb.EphemeralClient()
collection = client.create_collection("field", embedding_function=None)
for i in range(0, 0 if collapse else len(ids), 500):
    collection.add(ids=ids[i : i + 500], embeddings=vectors[i : i + 500])
db = sqlite3.connect(":memory:")
db.execute("CREATE VIRTUAL TABLE docs USING fts5(id UNINDEXED,body)")
db.executemany("INSERT INTO docs VALUES (?,?)", texts.items())
positions = {k: i for i, k in enumerate(ids)}
name = "collapse" if collapse else "scale"
with Path(f"{name}-{size}.jsonl").open("x") as out:
    print(json.dumps(project.digest()), file=out)
    for q, vec in zip(project.questions, queries, strict=True):
        expr = " OR ".join(f'"{word}"' for word in re.findall(r"\w+", q.prompt))
        lexical = [
            k
            for (k,) in db.execute(
                "SELECT id FROM docs WHERE docs MATCH ? ORDER BY rank,id LIMIT 128",
                (expr,),
            )
        ]
        dense = [ids[i] for i in np.argsort(-(vectors @ vec), kind="stable")[:128]]
        merged = fuse(lexical, dense, depth=128)
        lore = select(q.prompt, mmr(merged, texts, weight=0.75), texts)
        if collapse:
            # Keep the first eligible source for each exact body in the fused pool.
            unique = {}
            for uid in merged:
                unique.setdefault(texts[uid], uid)
            reduced = select(
                q.prompt, mmr(list(unique.values()), texts, weight=0.75), texts
            )
            rankings = (lore, reduced)
        else:
            chroma = collection.query(query_embeddings=[vec.tolist()], n_results=50)[
                "ids"
            ][0]
            rankings = (dense, chroma, lore)
        print(
            json.dumps(
                [[positions[k] for k in row[:10]] for row in rankings],
                separators=(",", ":"),
            ),
            file=out,
        )
