from pathlib import Path
from uuid import uuid4

import pytest

from lore import evolution
from lore.codex import Note, remember
from lore.evolution import Proposal, consolidate, groups
from lore.index import search
from lore.memory import Memory
from lore.records import Records
from lore.storage import Conflict


def project(root: Path) -> Records:
    records = Records("loja", root / "private", root / "shared")
    for folder in (records.private, records.shared):
        folder.mkdir(parents=True)
    return records


def note(records: Records, text: str, source: str) -> Memory:
    return remember(records, Note(title="Fila de pedidos", text=text, source=source))


def test_migration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    records = project(tmp_path)
    other = project(tmp_path / "other")
    note(other, "Fila usa RabbitMQ", "ADR-1")
    old = note(records, "Fila usa RabbitMQ", "ADR-1")
    plan = note(records, "Fila planeja migrar para Kafka", "ADR-1")
    (batch,) = groups(records)
    assert batch["distinct_sources"] == 1
    assert len(groups(records, 1)[0]["base"]) == 1
    noop = Proposal(
        project="loja", operation="noop", base=batch["base"], reason="Intenção"
    )
    assert consolidate(records, noop, reject=True)["status"] == "rejected"
    assert groups(records)
    consolidate(records, noop, approve=consolidate(records, noop)["review"])
    assert not groups(records)
    assert search(records, "RabbitMQ", 10)
    done = note(records, "Fila migrou para Kafka", "DEPLOY-1")
    assert groups(records)[0]["distinct_sources"] == 2
    proposal = Proposal(
        project="loja",
        operation="replace",
        base={m.metadata.id: m.revision for m in [old, done]},
        retire=(old.metadata.id,),
        title="Pedidos",
        text="Agora a fila usa Kafka",
        reason="implantado",
    )
    preview = consolidate(records, proposal)
    assert preview["diff"] and str(old.metadata.id) in preview["sources"]
    with pytest.raises(Conflict):
        consolidate(
            records,
            proposal.model_copy(update={"reason": "outra"}),
            approve=preview["review"],
        )
    with monkeypatch.context() as patch:

        def fail(path: Path, data: bytes) -> None:
            raise InterruptedError

        patch.setattr(evolution, "publish", fail)
        with pytest.raises(InterruptedError):
            consolidate(records, proposal, approve=preview["review"])
    with pytest.raises(Conflict):
        search(records, "Kafka", 5)
    evidence = records.private / f"{done.metadata.id}.md"
    original = evidence.read_bytes()
    evidence.write_bytes(original.replace(b"migrou", b"NAO migrou"))
    with pytest.raises(Conflict):
        consolidate(records, resume=True)
    evidence.write_bytes(original)
    assert consolidate(records, resume=True)["status"] == "applied"
    assert (
        consolidate(records, proposal, approve=preview["review"])["status"]
        == "already-applied"
    )
    assert not search(records, "RabbitMQ", 5)
    assert search(records, "RabbitMQ", 5, history=True)
    assert search(records, "Kafka", 5)
    assert search(other, "RabbitMQ", 5)
    assert len(list(records.files())) == 4
    assert records.show(plan.metadata.id) == plan


def test_reject_stale_cycle_missing(tmp_path: Path) -> None:
    records = project(tmp_path)
    first = note(records, "Uma decisão", "a")
    second = note(records, "Outra decisão", "b")
    proposal = Proposal(
        project="loja",
        operation="dispute",
        base={first.metadata.id: first.revision},
        retire=(first.metadata.id,),
        reason="conflito",
    )
    token = consolidate(records, proposal)["review"]
    path = records.locate(first.metadata.id)[0]
    path.write_bytes(first.render() + b"edit")
    with pytest.raises(Conflict):
        consolidate(records, proposal, approve=token)
    path.write_bytes(first.render())
    other = records.locate(second.metadata.id)[0]
    for target in (uuid4(), first.metadata.id):
        changed = second.model_copy(
            update={
                "metadata": second.metadata.model_copy(
                    update={"sources": (str(target),)}
                )
            }
        )
        other.write_bytes(changed.render())
        if target == first.metadata.id:
            back = first.model_copy(
                update={
                    "metadata": first.metadata.model_copy(
                        update={"sources": (str(second.metadata.id),)}
                    )
                }
            )
            path.write_bytes(back.render())
            proposal = proposal.model_copy(
                update={"base": {first.metadata.id: back.revision}}
            )
        with pytest.raises((Conflict, ValueError)):
            consolidate(records, proposal)


@pytest.mark.parametrize("operation", ["create", "merge", "dispute"])
def test_operations(tmp_path: Path, operation: str) -> None:
    records = project(tmp_path)
    a = note(records, "Fila de pedidos", "S1")
    b = note(records, "Fila de pedidos", "S2")
    proposal = Proposal.model_validate(
        {
            "project": "loja",
            "operation": operation,
            "reason": "teste",
            "base": {m.metadata.id: m.revision for m in [a, b]},
            "retire": [] if operation == "create" else [a.metadata.id, b.metadata.id],
            **(
                {}
                if operation == "dispute"
                else {"title": "Síntese", "text": "Fila de pedidos"}
            ),
        }
    )
    preview = consolidate(records, proposal)
    with pytest.raises(Conflict):
        consolidate(records, proposal, approve=preview["review"], share=True)
    assert (
        consolidate(records, proposal, approve=preview["review"])["status"] == "applied"
    )
    assert len(list(records.files())) == (2 if operation == "dispute" else 3)


def test_history_and_unicode(tmp_path: Path) -> None:
    records = project(tmp_path)
    a = note(records, "Fila de pedidos", "ADR-1")
    b = note(records, "Fila de pedidos", "DEPLOY-1")
    proposal = Proposal(
        project="loja",
        operation="merge",
        base={m.metadata.id: m.revision for m in [a, b]},
        retire=(a.metadata.id, b.metadata.id),
        title="Fila de pedidos",
        text="😀" * 30000,
        reason="teste",
    )
    preview = consolidate(records, proposal)
    consolidate(records, proposal, approve=preview["review"])
    assert (
        consolidate(records, proposal, approve=preview["review"])["status"]
        == "already-applied"
    )
    note(records, "Fila de pedidos", "ADR-2")
    assert groups(records)[0]["distinct_sources"] == 3


def test_resume_link(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    records = project(tmp_path)
    a = note(records, "Fila de pedidos", "ADR-1")
    proposal = Proposal(
        project="loja",
        operation="create",
        base={a.metadata.id: a.revision},
        title="Síntese",
        text="Fila",
        reason="teste",
    )
    preview = consolidate(records, proposal)

    def crash(path: Path, data: bytes) -> None:
        temp = path.parent / f".lore-{path.name}-left.tmp"
        temp.write_bytes(data)
        path.hardlink_to(temp)
        raise InterruptedError

    with monkeypatch.context() as patch:
        patch.setattr(evolution, "publish", crash)
        with pytest.raises(InterruptedError):
            consolidate(records, proposal, approve=preview["review"])
    consolidate(records, resume=True)
    assert len(list(records.files())) == 2
    assert not list(records.private.glob("*.tmp"))


def test_adopt_confirmed_change(tmp_path: Path) -> None:
    from lore.codex import authorize

    records = project(tmp_path)
    authorize(records, "all", tmp_path)
    first = note(records, "Use RabbitMQ", "ADR-A")
    remember(records, Note(title="Other", text="Independent", source="ADR-C"))
    later = note(records, "Use Kafka", "ADR-B")
    (proposal,) = evolution.updates(records)
    assert proposal.retire == (first.metadata.id,)
    token = consolidate(records, proposal)["review"]
    assert consolidate(records, proposal, approve=token)["status"] == "applied"
    docs = {m.metadata.id: m for _, m in records.validated_files()}
    assert docs[first.metadata.id].metadata.status == "superseded"
    saved = docs[later.metadata.id]
    assert saved.metadata.claim_kind == "decision" and saved.metadata.supersedes == (
        first.metadata.id,
    )
    assert saved.body == later.body
    assert evolution.updates(records) == []
    reverse = remember(
        records,
        Note(title="New name", text="Use RabbitMQ", source=str(saved.metadata.id)),
    )
    (change,) = evolution.updates(records)
    token = consolidate(records, change)["review"]
    records.forget(reverse.metadata.id, "stale", False)
    with pytest.raises(Conflict):
        consolidate(records, change, approve=token)
    authorize(records, "off", None)
    with pytest.raises(Conflict):
        evolution.updates(records)


def test_choice_spacing(tmp_path: Path) -> None:
    from lore.codex import authorize

    records = project(tmp_path)
    authorize(records, "all", tmp_path)
    a = note(records, "RabbitMQ", "ADR-A")
    b = note(records, "Kafka", "ADR-B")
    for m in (a, b):
        (records.private / f"{m.metadata.id}.md").write_bytes(
            Memory(metadata=m.metadata, body=m.body.replace("\n\n", "\n")).render()
        )
    assert len(evolution.updates(records)) == 1
    note(records, "Kafka", "ADR-C")
    assert len(evolution.updates(records)) == 1


def test_coalesce_private_decisions(tmp_path: Path) -> None:
    from lore.codex import authorize

    records = project(tmp_path)
    authorize(records, "all", tmp_path)
    a = note(records, "Queue enabled", "ADR-A")
    b = note(records, "Queue enabled", "ADR-B")
    opposite = note(records, "Queue disabled", "ADR-C")
    (plan,) = evolution.duplicates(records)
    assert plan.retire == (a.metadata.id,)
    preview = consolidate(records, plan)
    invalid = plan.model_copy(
        update={
            "base": {**plan.base, opposite.metadata.id: opposite.revision},
            "retire": (*plan.retire, opposite.metadata.id),
        }
    )
    with pytest.raises(Conflict):
        consolidate(records, invalid)
    for status in ("applied", "already-applied"):
        assert consolidate(records, plan, approve=preview["review"])["status"] == status
    by_id = {m.metadata.id: m for _, m in records.validated_files()}
    active = by_id[b.metadata.id]
    assert active.metadata.sources == ("ADR-B", "ADR-A")
    assert active.metadata.claim_kind == "decision"
    assert active.metadata.supersedes == (a.metadata.id,)
    assert by_id[a.metadata.id].metadata.status == "superseded"
    assert by_id[opposite.metadata.id].revision == opposite.revision
    assert not evolution.duplicates(records)
    # An unrelated active contradiction still requires review.
    from lore.codex import remember_batch

    data = b'[{"title":"Fila de pedidos","text":"Queue enabled","source":"ADR-A"}]'
    assert remember_batch(records, data) == [{"status": "review"}]
    c = note(records, "Queue enabled", "ADR-D")
    (next_plan,) = evolution.duplicates(records)
    token = consolidate(records, next_plan)["review"]
    records.forget(c.metadata.id, "outdated", False)
    with pytest.raises(Conflict):
        consolidate(records, next_plan, approve=token)


def test_merged_decision_is_still_covered(tmp_path: Path) -> None:
    from lore.codex import authorize, remember_batch
    from lore.coverage import audit

    records = project(tmp_path)
    authorize(records, "all", tmp_path)
    note(records, "Queue enabled", "ADR-A")
    newer = note(records, "Queue enabled", "ADR-B")
    (plan,) = evolution.duplicates(records)
    consolidate(records, plan, approve=consolidate(records, plan)["review"])
    data = b'[{"title":"Fila de pedidos","text":"Queue enabled","source":"ADR-A"}]'
    assert remember_batch(records, data) == [
        {"status": "existing", "id": str(newer.metadata.id)}
    ]
    assert audit(records, None, data)["coverage"] == 1
    note(records, "Queue enabled", "ADR-C")
    (repeat,) = evolution.duplicates(records)
    consolidate(records, repeat, approve=consolidate(records, repeat)["review"])
    assert audit(records, None, data)["coverage"] == 1
