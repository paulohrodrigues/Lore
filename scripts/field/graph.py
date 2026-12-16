"""Run Graphiti's native edge search on pre-existing, unmodified facts."""

import asyncio
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from graphiti_core import Graphiti
from graphiti_core.driver.relate_driver import RelateDriver
from graphiti_core.edges import EntityEdge
from graphiti_core.embedder.client import EmbedderClient
from graphiti_core.nodes import EntityNode

rows = json.loads(Path("mapping.json").read_text())
questions = json.loads(Path("data.json").read_text())["questions"]
queries = dict(zip(questions, np.load("queries.npy"), strict=True))


class Lookup(EmbedderClient):
    async def create(self, input_data):
        text = input_data if isinstance(input_data, str) else input_data[0]
        return queries[text].tolist()


async def run():
    driver = RelateDriver(":memory:")
    graph = Graphiti(graph_driver=driver, embedder=Lookup())
    try:
        await graph.build_indices_and_constraints()
        project = EntityNode(name="Field", group_id="field")
        await project.save(driver)
        start = time.perf_counter()
        for i, ((uid, body), vector) in enumerate(
            zip(rows, np.load("docs.npy"), strict=True)
        ):
            node = EntityNode(name=uid, group_id="field")
            await node.save(driver)
            edge = EntityEdge(
                uuid=uid,
                group_id="field",
                source_node_uuid=project.uuid,
                target_node_uuid=node.uuid,
                name="HAS_NOTE",
                fact=body,
                fact_embedding=vector.tolist(),
                created_at=datetime.now(UTC),
            )
            await edge.save(driver)
            if i % 500 == 0:
                print(i, flush=True)
        print("Build seconds", time.perf_counter() - start, flush=True)
        rankings, times = [], []
        mapping = dict(rows)
        for query in questions:
            start = time.perf_counter()
            edges = await graph.search(query, group_ids=["field"], num_results=50)
            times.append(1000 * (time.perf_counter() - start))
            if any(mapping[e.uuid] != e.fact for e in edges):
                raise ValueError("Unexpected edge")
            rankings.append([e.uuid for e in edges])
        print("Search ms p50 p95", np.percentile(times, [50, 95]))
        return rankings
    finally:
        await graph.close()


results = asyncio.run(run())
with Path("graphiti.json").open("x") as output:
    json.dump(results, output)
