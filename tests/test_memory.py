from pathlib import Path

import pytest

from lore.memory import MAX_BYTES, Memory

EXAMPLE = (Path(__file__).parents[1] / "examples/decisao.md").read_text()


@pytest.mark.parametrize(
    ("kind", "status"),
    [
        ("episodic", "active"),
        ("semantic", "superseded"),
        ("procedural", "disputed"),
        ("decisional", "expired"),
        ("operational", "invalidated"),
    ],
)
def test_roundtrip(kind: str, status: str) -> None:
    raw = (
        EXAMPLE.replace("decisional", kind)
        .replace("active", status)
        .replace("visibility: private", "")
    )
    memory = Memory.parse(raw.encode())
    assert memory.metadata.visibility == "private"
    assert Memory.parse(memory.render()) == memory
    assert Memory.parse(raw.replace("\n", "\r\n").encode()).revision == memory.revision
    assert Memory.parse((raw + "mudança").encode()).revision != memory.revision


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("schema_version: 1", "schema_version: true"),
        ("author: equipe-exemplo", "author: ' '"),
        ("active", "unknown"),
        ("private", "public"),
        ("decisional", "unknown"),
        ("tags:", "author: duplicate\ntags:"),
        ("sources: []", "sources: &list []"),
        ("sources: []", "sources: !!python/object:os.system []"),
        ("updated_at: '2026", "updated_at: '2025"),
        ("00Z", "00+02:00"),
        ("valid_until: null", "valid_until: '2020-01-01T00:00:00Z'"),
        ("supersedes: []", "supersedes: [550e8400-e29b-41d4-a716-446655440000]"),
        ("# Mensageria", "Mensageria"),
        ("id: 550", "id: xxx"),
    ],
)
def test_invalid(old: str, new: str) -> None:
    with pytest.raises(ValueError):
        Memory.parse(EXAMPLE.replace(old, new).encode())


def test_size() -> None:
    with pytest.raises(ValueError):
        Memory.parse(EXAMPLE.encode() + b"x" * MAX_BYTES)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("sources: []", "sources: [550E8400-E29B-41D4-A716-446655440000]"),
        ("author: equipe-exemplo", r'author: "A\0Z"'),
        ("'2026-12-11T10:00:00Z'", "2026-12-11T10:00:00.1234567Z"),
        ("tags: [mensageria]", "tags: [" + ",".join(["x"] * 5000) + "]"),
    ],
)
def test_invalid_normalization(old: str, new: str) -> None:
    with pytest.raises(ValueError):
        Memory.parse(EXAMPLE.replace(old, new).encode())
