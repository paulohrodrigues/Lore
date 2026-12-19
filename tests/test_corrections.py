import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from lore import codex, evolution
from lore.cli import app
from lore.coverage import audit
from lore.index import search
from lore.records import Records
from lore.storage import Conflict, Storage, initialize

run = codex.auto_capture
OLD = {
    "title": "Coupon validity",
    "text": "Expire after seven days.",
    "source": "SHOP-32",
}
NEW = dict(OLD, text="Expire after ten days.", source="SHOP-33")


@pytest.fixture
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Records:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("CODEX_THREAD_ID", "one")
    repo = tmp_path / "shop"
    repo.mkdir()
    monkeypatch.chdir(repo)
    initialize(Storage.LOCAL, None)
    records = Records.open(None)
    codex.authorize(records, "all", tmp_path)
    run(records, "on")
    codex.remember(records, codex.Note.model_validate(OLD))
    return records


def stage(r: Records, note: dict[str, str], thread: str = "one") -> None:
    run(r, "stage", thread, json.dumps([note]).encode())


def target(r: Records, thread: str = "one") -> bytes:
    return json.dumps(run(r, "review", thread)["items"][0]["target"]).encode()


def test_cli_replacement_and_reversal(store: Records) -> None:
    stage(store, NEW)
    assert run(store, "flush", "one")["pending"] == 1
    runner = CliRunner()
    response = runner.invoke(app, ["auto-capture", "review"])
    row = json.loads(response.stdout)["items"][0]
    assert row["sources"] == [OLD["source"]] and OLD["text"] in row["previous"]
    payload = json.dumps(row["target"])
    args = ["auto-capture", "correct"]
    assert runner.invoke(app, args, input=payload).exit_code != 0
    args.append("--confirmed")
    done = runner.invoke(app, args, input=payload)
    assert done.exit_code == 0, done.output
    assert json.loads(done.stdout)["pending"] == 0
    assert runner.invoke(app, args, input=payload).exit_code != 0
    assert not search(store, "seven", 5)
    assert len(search(store, "seven", 5, history=True)) == 1
    assert len(search(store, "ten", 5)) == 1
    assert audit(store, "one", json.dumps([NEW]).encode())["coverage"] == 1
    stage(store, dict(OLD, source="SHOP-34"))
    run(store, "correct", "one", target(store))
    assert not search(store, "ten", 5)
    assert len(search(store, "seven", 5)) == 1
    assert len(search(store, "coupon", 5, history=True)) == 3
    assert not list(store.shared.glob("*.md"))


def test_stale_target_and_thread_isolation(store: Records) -> None:
    stage(store, NEW)
    assert run(store, "review", "two")["items"] == []
    t = target(store)
    stage(store, NEW, "two")
    with pytest.raises(Conflict):
        run(store, "correct", "two", t)
    other = target(store, "two")
    run(store, "correct", "one", t)
    with pytest.raises(Conflict):
        run(store, "correct", "two", other)
    assert run(store, "flush", "two")["pending"] == 0
    assert len(list(store.files())) == 2


@pytest.mark.parametrize(
    "change", [{"source": OLD["source"]}, {"title": "Other"}, {"text": OLD["text"]}]
)
def test_no_target(store: Records, change: dict[str, str]) -> None:
    stage(store, {**NEW, **change})
    assert "target" not in run(store, "review", "one")["items"][0]


def test_denied_and_ambiguous(store: Records) -> None:
    stage(store, NEW)
    t = target(store)
    stage(store, dict(NEW, text="Expires tomorrow", source="SHOP-35"))
    assert all("target" not in r for r in run(store, "review", "one")["items"])
    with pytest.raises(Conflict):
        run(store, "correct", "one", t)
    run(store, "discard", "one")
    stage(store, NEW)
    codex.remember(
        store, codex.Note.model_validate(dict(OLD, text="Other", source="SHOP-99"))
    )
    with pytest.raises(Conflict):
        run(store, "correct", "one", t)
    codex.authorize(store, "shared", Path.cwd())
    for action in ("review", "correct"):
        with pytest.raises(Conflict):
            run(store, action, "one", t)


def test_recovery_and_no_generic_bypass(
    store: Records, monkeypatch: pytest.MonkeyPatch
) -> None:
    stage(store, NEW)
    t = target(store)
    old = json.loads(t)
    proposal = evolution.Proposal.model_validate(
        {
            "project": store.project,
            "operation": "correct",
            "base": {old["id"]: old["revision"]},
            "retire": [old["id"]],
            "title": NEW["title"],
            "text": NEW["text"],
            "reason": NEW["source"],
        }
    )
    with pytest.raises(Conflict):
        evolution.consolidate(store, proposal)
    with monkeypatch.context() as patch:
        patch.setattr(evolution, "publish", Mock(side_effect=InterruptedError))
        with pytest.raises(InterruptedError):
            run(store, "correct", "one", t)
    assert evolution.consolidate(store, resume=True)["status"] == "applied"
    assert run(store, "flush", "one")["pending"] == 0
    assert len(search(store, "ten", 5)) == 1
    assert not search(store, "seven", 5)
    assert len(list(store.files())) == 2


def test_source_identity_after_normalization(store: Records) -> None:
    stage(store, dict(NEW, source=" SHOP-32 "))
    assert "target" not in run(store, "review", "one")["items"][0]
    assert run(store, "flush", "one")["pending"] == 1
    assert audit(store, "one", json.dumps([OLD]).encode())["coverage"] == 1
    run(store, "discard", "one")
    stage(store, NEW)
    t = target(store)
    stage(store, dict(NEW, source=" SHOP-33 ", text="Different", title="Different"))
    assert all("target" not in row for row in run(store, "review", "one")["items"])
    with pytest.raises(Conflict):
        run(store, "correct", "one", t)
    assert len(list(store.files())) == 1
