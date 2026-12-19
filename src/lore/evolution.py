"""Local human-reviewed evolution. No agent invocation and no implicit sharing."""

import hashlib
import json
import re
from datetime import UTC, datetime
from difflib import unified_diff
from graphlib import TopologicalSorter
from pathlib import Path
from typing import Any, Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from filelock import FileLock
from pydantic import BaseModel, ConfigDict, Field

from lore.codex import atomic
from lore.index import rebuild
from lore.memory import MAX_STORED_BYTES, Memory, Metadata, Text
from lore.records import (
    SECRET,
    Records,
    check_path,
    check_private_references,
    publish,
    read_bytes,
)
from lore.runtime import wait_seconds
from lore.storage import Conflict, directory

POLICY = "evolution-v1"
LIMIT = 12


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    project: Text
    operation: Literal[
        "create", "merge", "replace", "dispute", "noop", "adopt", "coalesce", "correct"
    ]
    base: dict[UUID, str] = Field(min_length=1, max_length=LIMIT)
    retire: tuple[UUID, ...] = ()
    title: Text | None = None
    text: str | None = Field(default=None, max_length=64000)
    reason: Text


def checksum(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def roots(key: UUID, docs: dict[UUID, Memory], seen: set[UUID]) -> set[str]:
    if key in seen:
        return set()
    seen.add(key)
    result: set[str] = set()
    for source in docs[key].metadata.sources:
        try:
            ref = UUID(source)
        except ValueError:
            result.add(" ".join(source.casefold().split()))
        else:
            if (
                ref in docs
                and docs[ref].metadata.visibility == docs[key].metadata.visibility
            ):
                result.update(roots(ref, docs, seen))
    return result


def groups(
    records: Records, limit: int = LIMIT, *, shared: bool = False
) -> list[dict[str, Any]]:
    if not 1 <= limit <= LIMIT:
        raise ValueError
    with FileLock(
        str(records.private.parent / "records.lock"), timeout=wait_seconds.get(5)
    ):
        folder = directory(records.private.parent / "audit")
        done: set[str] = set()
        for path in folder.glob("*.json"):
            data = json.loads(read_bytes(path))
            if data["policy"] == POLICY:
                done.update(data["consumed"])
        now = datetime.now(UTC)
        history = {
            m.metadata.id: m
            for _, m in records.validated_files()
            if (m.metadata.visibility == "shared") == shared
        }
        docs = {key: m for key, m in history.items() if m.metadata.current(now)}
        batches: list[dict[str, Any]] = []
        remaining = limit
        used: set[UUID] = set()

        def terms(key: UUID) -> set[str]:
            memory = docs[key]
            return set(re.findall(r"\w{3,}", memory.body[:1024].casefold())) | set(
                memory.metadata.tags
            )

        order = sorted(docs, key=str)
        for key in order:
            if not remaining:
                break
            if key in used or docs[key].revision in done:
                continue
            topic = terms(key)

            def similarity(other: UUID, topic: set[str] = topic) -> float:
                words = terms(other)
                return len(topic & words) / max(1, len(topic | words))

            neighbors = [
                k
                for k in order
                if k != key
                and k not in used
                and (
                    similarity(k) >= 0.2
                    or set(docs[key].metadata.tags) & set(docs[k].metadata.tags)
                )
            ]
            batch = [
                key,
                *sorted(neighbors, key=similarity, reverse=True)[: remaining - 1],
            ]
            used.update(batch)
            remaining -= len(batch)
            batches.append(
                {
                    "project": records.project,
                    "scope": docs[key].metadata.visibility,
                    "base": {str(k): docs[k].revision for k in batch},
                    "titles": [docs[k].body.splitlines()[0][2:] for k in batch],
                    "distinct_sources": len(
                        set[str]().union(*(roots(k, history, set()) for k in batch))
                    ),
                }
            )
        return batches


def changes_choice(old: Memory, new: Memory) -> bool:
    a, b = old.metadata, new.metadata
    return (
        all(
            m.type == "decisional"
            and m.claim_kind == "decision"
            and m.visibility == "private"
            and m.sources
            for m in (a, b)
        )
        and a.valid_from < b.valid_from
        and old.body.partition("\n")[2].strip() != new.body.partition("\n")[2].strip()
        and (
            old.body.partition("\n")[0].casefold()
            == new.body.partition("\n")[0].casefold()
            or str(a.id) in b.sources
        )
    )


def updates(records: Records) -> list[Proposal]:
    from lore.codex import private_access, session_lock

    with (
        session_lock(records),
        FileLock(str(records.private.parent / "records.lock"), timeout=5),
    ):
        private_access(records)
        now = datetime.now(UTC)
        docs = {
            m.metadata.id: m
            for _, m in records.validated_files()
            if m.metadata.current(now)
            and m.metadata.visibility == "private"
            and m.metadata.type == "decisional"
            and m.metadata.claim_kind == "decision"
        }
        latest: dict[str, Memory] = {}
        proposals: list[Proposal] = []
        for new in sorted(
            docs.values(), key=lambda m: (m.metadata.valid_from, str(m.metadata.id))
        ):
            heading = new.body.partition("\n")[0].casefold()
            candidates: dict[UUID, Memory] = {}
            if heading in latest:
                previous = latest[heading]
                candidates[previous.metadata.id] = previous
            for ref in new.metadata.sources:
                try:
                    key = UUID(ref)
                except ValueError:
                    continue
                if key in docs:
                    candidates[key] = docs[key]
            latest[heading] = new
            for old in candidates.values():
                if changes_choice(old, new):
                    proposals.append(
                        Proposal(
                            project=records.project,
                            operation="adopt",
                            base={m.metadata.id: m.revision for m in (old, new)},
                            retire=(old.metadata.id,),
                            reason="Review later decision against earlier evidence. Recency alone does not establish replacement.",
                        )
                    )
        return proposals[-LIMIT:]


def duplicate_key(m: Memory) -> tuple[str, tuple[str, ...], datetime | None] | None:
    meta = m.metadata
    if (
        meta.visibility != "private"
        or meta.type != "decisional"
        or meta.claim_kind != "decision"
        or not meta.sources
    ):
        return None
    return m.body, meta.tags, meta.valid_until


def duplicates(records: Records) -> list[Proposal]:
    from lore.codex import private_access, session_lock

    with (
        session_lock(records),
        FileLock(str(records.private.parent / "records.lock"), timeout=5),
    ):
        private_access(records)
        now = datetime.now(UTC)
        groups: dict[tuple[str, tuple[str, ...], datetime | None], list[Memory]] = {}
        for _, doc in records.validated_files():
            key = duplicate_key(doc)
            if key is not None and doc.metadata.current(now):
                groups.setdefault(key, []).append(doc)
        results: list[Proposal] = []
        for group in groups.values():
            if len(group) < 2:
                continue
            batch = sorted(
                group,
                key=lambda m: (m.metadata.valid_from, str(m.metadata.id)),
                reverse=True,
            )[:LIMIT]
            results.append(
                Proposal(
                    project=records.project,
                    operation="coalesce",
                    base={m.metadata.id: m.revision for m in batch},
                    retire=tuple(m.metadata.id for m in batch[1:]),
                    reason="Identical decision content, tags and expiry. Verify the sources and scope before consolidation.",
                )
            )
            if len(results) == LIMIT:
                break
        return results


def prepare(
    records: Records, proposal: Proposal, when: datetime
) -> tuple[str, dict[str, Any], dict[Path, Memory]]:
    docs = {m.metadata.id: (path, m) for path, m in records.validated_files()}
    if proposal.project != records.project:
        raise Conflict("Projeto divergente.")
    selected: dict[UUID, Memory] = {}
    for key, revision in proposal.base.items():
        if (
            key not in docs
            or docs[key][1].revision != revision
            or not docs[key][1].metadata.current(datetime.now(UTC))
        ):
            raise Conflict("Fonte ausente, desatualizada ou fora da vigência.")
        selected[key] = docs[key][1]
    scopes = {m.metadata.visibility for m in selected.values()}
    if len(scopes) != 1:
        raise Conflict("Escopos incompatíveis.")
    scope = next(iter(selected.values())).metadata.visibility
    op = proposal.operation
    retire = set(proposal.retire)
    create = op in ("replace", "create", "merge", "correct")
    if (
        not retire <= selected.keys()
        or len(retire) != len(proposal.retire)
        or bool(retire)
        != (op in ("merge", "replace", "dispute", "adopt", "coalesce", "correct"))
    ):
        raise ValueError("Conjunto de substituições inválido.")
    if (
        op == "merge"
        and len(retire) < 2
        or op == "replace"
        and (len(retire) != 1 or len(selected) < 2)
    ):
        raise ValueError("Faltam fontes.")
    if (
        create
        and not (proposal.title and proposal.text and proposal.text.strip())
        or not create
        and (proposal.title or proposal.text is not None)
    ):
        raise ValueError("Conteúdo divergente da operação.")
    token = checksum(
        [
            POLICY,
            str(records.private),
            when.isoformat(),
            proposal.model_dump(mode="json"),
        ]
    )
    changes: dict[Path, Memory] = {}
    for key in sorted(retire, key=str):
        original = selected[key]
        fields = original.metadata.model_dump()
        fields.update(
            status="disputed" if op == "dispute" else "superseded", updated_at=when
        )
        changes[docs[key][0]] = Memory(
            metadata=Metadata.model_validate(fields), body=original.body
        )
    if op == "coalesce":
        keys = {duplicate_key(m) for m in selected.values()}
        keep = selected.keys() - retire
        if len(keys) != 1 or None in keys or len(keep) != 1 or not retire:
            raise Conflict("Only identical private decisions can be consolidated.")
        retained = selected[next(iter(keep))]
        source_ids = tuple(sorted(retire, key=str))
        sources = tuple(
            dict.fromkeys(
                source
                for doc in (retained, *(selected[k] for k in source_ids))
                for source in doc.metadata.sources
            )
        )
        meta_keep = retained.metadata.model_copy(
            update={
                "updated_at": when,
                "sources": sources,
                "supersedes": tuple(
                    dict.fromkeys((*retained.metadata.supersedes, *source_ids))
                ),
            }
        )
        changes[docs[retained.metadata.id][0]] = Memory(
            metadata=meta_keep, body=retained.body
        )
    if op == "adopt":
        if len(selected) != 2 or len(retire) != 1:
            raise ValueError
        prior = selected[next(iter(retire))]
        newer = selected[next(iter(selected.keys() - retire))]
        if not changes_choice(prior, newer):
            raise Conflict("Decisions cannot be reconciled.")
        meta_new = newer.metadata.model_copy(
            update={
                "updated_at": when,
                "supersedes": tuple(
                    dict.fromkeys((*newer.metadata.supersedes, prior.metadata.id))
                ),
            }
        )
        changes[docs[newer.metadata.id][0]] = Memory(metadata=meta_new, body=newer.body)
    if create:
        identifier = uuid5(NAMESPACE_URL, token)
        if identifier in docs:
            raise Conflict("Identidade já usada.")
        if op == "correct":
            from lore.corrections import candidate

            assert proposal.title and proposal.text
            prior = candidate(
                [m for _, m in docs.values()],
                proposal.title,
                proposal.text,
                proposal.reason,
            )
            if prior is None or retire != {prior.metadata.id} or len(selected) != 1:
                raise Conflict("The confirmed decision changed or became ambiguous.")
        meta = Metadata(
            schema_version=1,
            id=identifier,
            project=records.project,
            type="decisional" if op == "correct" else "semantic",
            status="active",
            claim_kind="decision" if op == "correct" else "fact",
            visibility=scope,
            author="codex" if op == "correct" else "lore",
            created_at=when,
            updated_at=when,
            valid_from=when,
            sources=(proposal.reason,)
            if op == "correct"
            else tuple(sorted(map(str, selected))),
            supersedes=tuple(sorted(retire, key=str)),
        )
        path = (
            records.shared if scope == "shared" else records.private
        ) / f"{identifier}.md"
        changes[path] = Memory(
            metadata=meta, body=f"# {proposal.title}\n\n{proposal.text}\n"
        )
    all_docs = {k: m for k, (_, m) in docs.items()}
    graph: dict[UUID, set[UUID]] = {}
    private = {k for k, m in all_docs.items() if m.metadata.visibility == "private"}
    for path, record in changes.items():
        changes[path] = records.from_file(path, record.render())
        all_docs[record.metadata.id] = changes[path]
        if scope == "shared":
            check_private_references(record, private)
    for key, record in all_docs.items():
        edges = set(record.metadata.supersedes)
        for source in record.metadata.sources:
            try:
                edges.add(UUID(source))
            except ValueError:
                pass
        if not edges <= all_docs.keys():
            raise Conflict("Referência inexistente.")
        if record.metadata.visibility == "shared" and edges & private:
            raise Conflict("Referência privada.")
        graph[key] = edges
    tuple(TopologicalSorter(graph).static_order())
    diffs: list[str] = []
    for path, record in changes.items():
        old = docs.get(record.metadata.id)
        before = old[1].render().decode() if old else ""
        diffs.extend(
            unified_diff(
                before.splitlines(),
                record.render().decode().splitlines(),
                fromfile=path.name,
                tofile=path.name,
                lineterm="",
            )
        )
    return (
        token,
        {
            "review": f"{when.timestamp()}:{token}",
            "operation": op,
            "scope": scope,
            "reason": proposal.reason,
            "sources": {str(k): m.render().decode() for k, m in selected.items()},
            "diff": diffs,
        },
        changes,
    )


def resume_locked(records: Records) -> dict[str, Any]:
    root = records.private.parent
    pending = root / "pending-evolution"
    data = json.loads(read_bytes(pending))
    token = data["token"]
    if (
        not re.fullmatch("[0-9a-f]{64}", token)
        or not re.fullmatch("[0-9a-f]{64}", data["key"])
        or data["scope"] not in ("private", "shared")
        or data["project"] != records.project
        or data["policy"] != POLICY
        or data.get("integrity")
        != checksum({k: v for k, v in data.items() if k != "integrity"})
    ):
        raise Conflict("Transação inválida.")
    folder = root / "operations" / token
    originals = Proposal.model_validate(data["proposal"])
    available = {m.metadata.id: m for _, m in records.validated_files(recovering=True)}
    revised = {
        change["before"]: change["after"]
        for change in data["changes"]
        if change["before"]
    }
    for key, revision in originals.base.items():
        current_record = available.get(key)
        if not current_record or current_record.metadata.visibility != data["scope"]:
            raise Conflict("Fonte ausente na retomada.")
        if current_record.revision == revised.get(revision):
            continue
        if current_record.revision != revision or not current_record.metadata.current(
            datetime.now(UTC)
        ):
            raise Conflict("Fonte alterada na retomada.")
    for change in data["changes"]:
        name = change["name"]
        if Path(name).name != name or not name.endswith(".md"):
            raise Conflict("Destino inválido.")
        destination = (
            records.shared if data["scope"] == "shared" else records.private
        ) / name
        check_path(destination)
        if not re.fullmatch("[0-9a-f]{64}", change["after"]):
            raise Conflict("Hash inválido.")
        source = folder / (change["after"] + ".md")
        after = records.from_file(destination, read_bytes(source))
        if after.revision != change["after"]:
            raise Conflict("Revisão corrompida.")
        current = (
            records.from_file(destination, read_bytes(destination)).revision
            if destination.exists()
            else None
        )
        if current == after.revision:
            continue
        if current != change["before"]:
            raise Conflict("Revisão alterada durante recuperação.")
        if current:
            atomic(destination, after.render())
        else:
            publish(destination, after.render())
    audit = directory(root / "audit") / (data["key"] + ".json")
    atomic(audit, json.dumps(data, ensure_ascii=False).encode())
    pending.unlink()
    return {"status": "applied", "token": token}


def consolidate(
    records: Records,
    proposal: Proposal | None = None,
    *,
    approve: str | None = None,
    reject: bool = False,
    share: bool = False,
    resume: bool = False,
    confirmed_correction: bool = False,
) -> dict[str, Any]:
    if confirmed_correction != bool(proposal and proposal.operation == "correct"):
        raise Conflict("Corrections require confirmed session capture.")
    root = records.private.parent
    with FileLock(str(root / "records.lock"), timeout=wait_seconds.get(5)):
        pending = root / "pending-evolution"
        if resume:
            if proposal or approve or reject or share:
                raise ValueError
            result = resume_locked(records)
        else:
            if proposal and SECRET.search(proposal.model_dump_json()):
                raise ValueError("Possível segredo.")
            if not proposal or (approve and reject):
                raise ValueError
            if pending.exists():
                raise Conflict(
                    "Consolidação interrompida. Execute lore consolidate --resume."
                )
            key = checksum([POLICY, sorted(proposal.base.values())])
            audit = directory(root / "audit") / (key + ".json")
            if audit.exists():
                previous = json.loads(read_bytes(audit))
                if previous["proposal"] == proposal.model_dump(mode="json"):
                    return {"status": "already-applied", "token": previous["token"]}
                raise Conflict("Lote já consolidado.")
            if reject:
                return {"status": "rejected"}
            now = datetime.now(UTC)
            when = (
                datetime.fromtimestamp(float(approve.split(":")[0]), UTC)
                if approve
                else now
            )
            if when > now or (now - when).total_seconds() > 86400:
                raise ValueError("Revisão expirada.")
            token, preview, changes = prepare(records, proposal, when)
            if confirmed_correction:
                approve = preview["review"]
            if not approve:
                return preview
            if preview["review"] != approve or (preview["scope"] == "shared") != share:
                raise Conflict("Aprovação divergente.")
            folder = directory(directory(root / "operations") / token)
            entries: list[dict[str, Any]] = []
            for path, memory in changes.items():
                old = (
                    records.from_file(path, read_bytes(path)) if path.exists() else None
                )
                if old:
                    if proposal.base.get(old.metadata.id) != old.revision:
                        raise Conflict("Revisão divergente.")
                    atomic(folder / (old.revision + ".md"), old.render())
                atomic(folder / (memory.revision + ".md"), memory.render())
                entries.append(
                    {
                        "name": path.name,
                        "before": old.revision if old else None,
                        "after": memory.revision,
                    }
                )
            data = {
                "key": key,
                "project": records.project,
                "scope": preview["scope"],
                "policy": POLICY,
                "token": token,
                "reviewed_at": now.isoformat(),
                "proposal": proposal.model_dump(mode="json"),
                "consumed": list(proposal.base.values())
                + [m.revision for m in changes.values()],
                "changes": entries,
            }
            data["integrity"] = checksum(data)
            encoded = json.dumps(data, ensure_ascii=False).encode()
            if len(encoded) > MAX_STORED_BYTES:
                raise ValueError("Auditoria grande demais.")
            atomic(pending, encoded)
            result = resume_locked(records)
            if confirmed_correction:
                result["id"] = str(uuid5(NAMESPACE_URL, token))
    rebuild(records)
    return result
