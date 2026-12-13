"""Exercise native dependencies without downloading a model."""

import os
import platform
import sqlite3
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import faiss
import numpy as np
import onnxruntime as ort
from onnx import TensorProto, helper


def check() -> None:
    print(platform.platform(), platform.machine(), sys.version, flush=True)
    assert (
        Path(sys.base_prefix)
        .resolve()
        .is_relative_to(Path(os.environ["UV_PYTHON_INSTALL_DIR"]).resolve())
    )
    for name in ("faiss-cpu", "numpy", "onnx", "onnxruntime"):
        print(name, version(name))
    cli = Path(sys.executable).with_name("lore.exe" if os.name == "nt" else "lore")
    subprocess.run([cli, "--version"], check=True, timeout=15)

    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE notes USING fts5(body)")
        db.execute("INSERT INTO notes VALUES ('decisão local'), ('outro projeto')")
        assert db.execute(
            "SELECT rowid FROM notes WHERE notes MATCH 'decisão'"
        ).fetchall() == [(1,)]
    print("FTS5 OK", sqlite3.sqlite_version)

    def tensor(name: str):
        return helper.make_tensor_value_info(name, TensorProto.FLOAT, [1, 2])

    graph = helper.make_graph(
        [helper.make_node("Neg", ["input"], ["output"])],
        "smoke",
        [tensor("input")],
        [tensor("output")],
    )
    model = helper.make_model(
        graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=8
    )
    session = ort.InferenceSession(
        model.SerializeToString(), providers=["CPUExecutionProvider"]
    )
    (query,) = session.run(None, {"input": np.array([[0, -1]], dtype=np.float32)})
    np.testing.assert_array_equal(query, [[0, 1]])
    index = faiss.IndexFlatIP(2)
    index.add(np.eye(2, dtype=np.float32))
    scores, ids = index.search(query, 1)
    np.testing.assert_array_equal(ids, [[1]])
    np.testing.assert_allclose(scores, [[1]])
    print("ONNX CPU + FAISS OK")


if __name__ == "__main__":
    check()
