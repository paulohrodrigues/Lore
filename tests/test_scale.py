import hashlib
import json
import sys
from datetime import timedelta
from pathlib import Path

import pytest

from benchmarks.fts5 import AS_OF, Document, materialize
from benchmarks.scale import sample, times
from lore.recall import recall
from lore.snapshot import fingerprint
from lore.vectors import Provider


def test_samples() -> None:
    small = sample(1000)
    large = sample(10000)
    assert small == large[:1000]
    assert len({item.id for item in large}) == 10000
    assert len({item.text for item in large}) == 2111
    assert times([1, 2, 3, 4]) == {"50": 2000.0, "95": 4000.0, "99": 4000.0}


def test_recheck(tmp_path: Path) -> None:
    pytest.importorskip("faiss")
    docs = [Document(project="loja", id="same", status="active", text="RabbitMQ")]
    provider = Provider("mock", 2, lambda texts: [[1, 0] for _ in texts])
    for sub in ["first", "second"]:
        folder = tmp_path / sub
        folder.mkdir()
        records, _ = materialize(folder, "loja", docs)
        entry = next(records.files())
        digest = hashlib.sha256(entry.read_bytes()).hexdigest()
        expected = hashlib.sha256(
            json.dumps([("private/" + entry.name, digest)]).encode()
        ).hexdigest()
        assert fingerprint(records) == expected
        assert "RabbitMQ" in recall(records, provider, "fila", now=AS_OF).context
        assert not recall(
            records, provider, "fila", now=AS_OF - timedelta(days=1)
        ).context
        assert not recall(
            records, provider, "fila", now=AS_OF, shared_only=True
        ).context
        assert len(provider.access) == 1
        entry.write_bytes(entry.read_bytes().replace(b"RabbitMQ", b"Kafka"))
        assert "Kafka" in recall(records, provider, "fila", now=AS_OF).context
        entry.unlink()
        assert not recall(records, provider, "fila", now=AS_OF).context
        if sys.platform == "linux":
            entry.symlink_to(tmp_path / "nothing")
            with pytest.raises(OSError):
                fingerprint(records)
