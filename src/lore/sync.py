"""Review local shared Markdown before contacting an explicitly bound remote."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from difflib import unified_diff
from ipaddress import IPv6Address
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from filelock import FileLock

from lore.codex import atomic
from lore.evolution import checksum
from lore.index import build, database, rebuild
from lore.memory import MAX_STORED_BYTES
from lore.records import (
    SECRET,
    Records,
    check_path,
    check_private_references,
    publish,
    read_bytes,
)
from lore.runtime import wait_seconds
from lore.storage import MARKER, REF, Conflict, Storage, git

BASE = "refs/lore/synchronized"
IDENTITY = ("-c", "user.name=Lore", "-c", "user.email=lore@localhost")
Files = dict[str, str]


@dataclass(frozen=True)
class Route:
    ref: str
    generation: str

    def __post_init__(self) -> None:
        slug = r"[a-z][a-z0-9-]{0,62}"
        if not re.fullmatch(
            rf"refs/heads/lore/(global|workspaces/{slug}/(shared|projects/{slug}))",
            self.ref,
        ) or not re.fullmatch("[0-9a-f]{32}", self.generation):
            raise Conflict("Invalid workspace destination.")

    def identity(self, records: Records) -> dict[str, str]:
        if records.shared.parent.name != Storage.EXTERNAL.value:
            raise Conflict("Dedicated sync requires git-external project storage.")
        return {"label": records.project, "ref": self.ref}


def normalize_remote(remote: str) -> str:
    """Validate locally before creating any persistent storage or binding."""
    if not remote or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in remote):
        raise ValueError("Invalid remote address.")
    if Path(remote).is_absolute():
        resolved = str(Path(remote).resolve())
        if any(c.isspace() for c in resolved):
            raise ValueError("Invalid remote path.")
        return resolved
    url = urlsplit(remote)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.password is not None
        or url.query
        or url.fragment
        or "\\" in remote
        or url.port == 0
    ):
        raise ValueError("Expected an absolute path or credential-free HTTPS URL.")
    if url.netloc.startswith("["):
        if not re.fullmatch(r"\[[0-9A-Fa-f:.]+\](?::[0-9]+)?", url.netloc):
            raise ValueError("Invalid IPv6 address.")
        IPv6Address(url.hostname)
    else:
        host = url.hostname.encode("idna").decode("ascii").removesuffix(".")
        if (
            url.netloc.endswith(":")
            or len(host) > 253
            or any(
                not re.fullmatch(
                    r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label
                )
                for label in host.split(".")
            )
        ):
            raise ValueError("Invalid HTTPS hostname.")
    return remote


def bind(records: Records, remote: str, *, route: Route | None = None) -> None:
    root = records.shared.parent
    if root.name not in (Storage.ORPHAN.value, Storage.EXTERNAL.value):
        raise Conflict("Use armazenamento Git.")
    remote = normalize_remote(remote)
    config = records.private.parent / "sync.json"
    with FileLock(
        str(records.private.parent / "records.lock"), timeout=wait_seconds.get(5)
    ):
        data = json.dumps(
            {
                "project": route.identity(records) if route else records.project,
                "remote": remote,
            }
        ).encode()
        if config.exists() and read_bytes(config) != data:
            raise Conflict("Remoto diferente do autorizado.")
        atomic(config, data)


def branch(root: Path) -> tuple[str, str, str]:
    ref = REF if root.name == Storage.ORPHAN.value else "refs/heads/main"
    if (
        root.name not in (Storage.ORPHAN.value, Storage.EXTERNAL.value)
        or git(root, "symbolic-ref", "HEAD") != ref
    ):
        raise Conflict("Branch de memória divergente.")
    if git(root, "symbolic-ref", "-q", "--no-recurse", BASE) or git(
        root, "symbolic-ref", "-q", "--no-recurse", ref
    ):
        raise Conflict("Referência simbólica recusada.")
    refs = dict(
        line.split(" ", 1)
        for line in git(
            root, "for-each-ref", "--format=%(refname) %(objectname)", ref, BASE
        ).splitlines()
    )
    base = refs.get(BASE, "")
    head = refs.get(ref, "")
    if head != base and (
        base
        or ref != REF
        or git(root, "rev-list", "--count", head) != "1"
        or git(root, "ls-tree", "--name-only", head) != ".lore-memory"
    ):
        raise Conflict("Há commits locais não sincronizados.")
    if git(root, "diff", "--cached", "--name-only"):
        raise Conflict("Há alterações preparadas no índice Git.")
    return ref, head, base


def tree(root: Path, sha: str, marker_text: str = MARKER) -> Files:
    if not sha:
        return {}
    files: Files = {}
    marker = False
    for entry in git(root, "ls-tree", "-rz", sha).strip("\0").split("\0"):
        kind, _, name = entry.partition("\t")
        if not re.fullmatch("100644 blob [a-f0-9]{40,64}", kind):
            raise Conflict("Objeto Git inesperado.")
        blob = kind.split()[-1]
        if int(git(root, "cat-file", "-s", blob)) > MAX_STORED_BYTES:
            raise Conflict("Arquivo Git grande demais.")
        text = git(root, "cat-file", "blob", blob) + "\n"
        if git(root, "hash-object", "--stdin", data=text) != blob:
            raise Conflict("Codificação inesperada.")
        if name == ".lore-memory" and text == marker_text + "\n":
            marker = True
        elif re.fullmatch(r"memories/[\w.-]+\.md", name):
            files[name[9:]] = text
        else:
            raise Conflict("Caminho Git não autorizado.")
    if not marker:
        raise Conflict("Remoto sem identificação Lore.")
    return files


def validate(
    records: Records, files: Files, private: set[UUID], semantic: bool = True
) -> None:
    ids: set[UUID] = set()
    topics: dict[str, str] = {}
    now = datetime.now(UTC)
    for name, text in files.items():
        if not re.fullmatch(r"[\w.-]+\.md", name):
            raise Conflict("Nome de memória inválido.")
        memory = records.from_file(records.shared / name, text.encode())
        check_private_references(memory, private)
        raw = (name + "\n" + text).lower().replace("-", "")
        if SECRET.search(name) or any(identifier.hex in raw for identifier in private):
            raise Conflict("Referência privada ou segredo no arquivo.")
        if memory.metadata.id in ids:
            raise Conflict("Identidade duplicada.")
        ids.add(memory.metadata.id)
        if semantic and memory.metadata.current(now):
            title = memory.body.splitlines()[0][2:].casefold().strip()
            subjects = [
                t.casefold()
                for t in memory.metadata.tags
                if t.casefold().startswith("subject:")
            ] or [title]
            for subject in subjects:
                if topics.setdefault(subject, memory.body) != memory.body:
                    raise Conflict(
                        "Duas afirmações vigentes no mesmo assunto. Revise e invalide a obsoleta."
                    )


def commit(repo: Path, files: Files, parent: str, marker_text: str = MARKER) -> str:
    def blob(text: str) -> str:
        return git(repo, "hash-object", "-w", "--stdin", data=text)

    listing = "".join(
        f"100644 blob {blob(text)}\t{name}\n" for name, text in sorted(files.items())
    )
    nested = git(repo, "mktree", data=listing)
    top = git(
        repo,
        "mktree",
        data=f"100644 blob {blob(marker_text + chr(10))}\t.lore-memory\n"
        + (f"040000 tree {nested}\tmemories\n" if files else ""),
    )
    return git(
        repo,
        *IDENTITY,
        "commit-tree",
        top,
        *(["-p", parent] if parent else []),
        "-m",
        "Approved shared memories",
    )


def integrate(
    records: Records,
    remote: str,
    local: Files,
    private: set[UUID],
    state: tuple[str, str, str],
    send: bool,
    route: Route | None = None,
) -> str:
    destination = route.ref if route else REF
    marker = f"{MARKER} {destination}" if route else MARKER
    root = records.shared.parent
    ref, head, base = state
    initial = tree(root, base, marker)
    if Path(remote).is_absolute():
        check_path(Path(remote))
    with TemporaryDirectory() as tmp:
        repo = Path(tmp)
        git(repo, "init", "--bare")
        if git(repo, "ls-remote", "--get-url", remote) != remote:
            raise Conflict("Endereço Git reescrito.")
        git(repo, "remote", "add", "authorized", remote)
        if git(repo, "remote", "get-url", "--push", "--all", "authorized") != remote:
            raise Conflict("Endereço de envio reescrito.")
        listing = git(
            repo,
            "-c",
            "http.followRedirects=false",
            "ls-remote",
            "--refs",
            remote,
            destination,
        )
        tip = listing.split()[0] if listing else ""
        if tip:
            git(
                repo,
                "-c",
                "http.followRedirects=false",
                "fetch",
                "--no-tags",
                "--no-recurse-submodules",
                remote,
                destination,
            )
            if git(repo, "rev-parse", "FETCH_HEAD") != tip:
                raise Conflict("Remoto alterado.")
            if base:
                git(repo, "merge-base", "--is-ancestor", base, tip)
            history = git(
                repo, "rev-list", tip, *(["^" + base] if base else [])
            ).splitlines()
            for revision in history:
                validate(records, tree(repo, revision, marker), private, False)
        elif base:
            raise Conflict("Branch remota removida.")
        incoming = tree(repo, tip, marker)
        if not initial.keys() <= local.keys() or not initial.keys() <= incoming.keys():
            raise Conflict("Exclusão física detectada. Use invalidação.")
        merged = dict(incoming)
        for name, text in local.items():
            if initial.get(name) != text:
                if incoming.get(name) not in (initial.get(name), text):
                    raise Conflict(
                        f"Conflito em {name}. Preserve as duas versões e reconcilie o conteúdo."
                    )
                merged[name] = text
        validate(records, merged, private)
        if send and merged != incoming:
            if Path(remote).is_absolute():
                check_path(Path(remote))
            if not tip:
                tip = commit(repo, {}, "", marker)
            new = commit(repo, merged, tip, marker)
            git(
                repo,
                "-c",
                "push.followTags=false",
                "-c",
                "http.followRedirects=false",
                "push",
                "--no-verify",
                remote,
                f"{new}:{destination}",
            )
            tip = new
        if not tip:
            return ""
        git(repo, "update-ref", REF, tip)
        git(
            root,
            "fetch",
            "--no-tags",
            "--no-recurse-submodules",
            "--no-write-fetch-head",
            str(repo),
            REF,
        )
        if branch(root) != state:
            raise Conflict("Branch alterada.")
        for name, text in merged.items():
            if local.get(name) == text:
                continue
            path = records.shared / name
            check_path(path)
            if name in local:
                if read_bytes(path) != local[name].encode():
                    raise Conflict("Alteração local concorrente.")
                atomic(path, text.encode())
            else:
                publish(path, text.encode())
        transaction = records.private.parent / "sync-index"
        atomic(
            transaction,
            json.dumps(
                {"tip": tip, "ref": ref, "prior": git(root, "write-tree")}
            ).encode(),
        )
        git(
            root,
            "update-ref",
            "--no-deref",
            "--stdin",
            data=f"update {ref} {tip} {head or '0' * 40}\nupdate {BASE} {tip} {base or '0' * 40}\n",
        )
        git(root, "read-tree", tip)
        transaction.unlink()
        return tip


def recover_index(records: Records) -> bool:
    root = records.shared.parent
    transaction = records.private.parent / "sync-index"
    if not transaction.exists():
        return False
    data = json.loads(read_bytes(transaction))
    tip = data["tip"]
    ref = data["ref"]
    if (
        ref not in (REF, "refs/heads/main")
        or not re.fullmatch("[a-f0-9]{40,64}", tip)
        or git(root, "symbolic-ref", "HEAD") != ref
    ):
        raise Conflict("Transação Git inválida.")
    current = git(
        root, "for-each-ref", "--format=%(refname) %(objectname)", ref, BASE
    ).splitlines()
    if f"{ref} {tip}" in current and f"{BASE} {tip}" in current:
        if git(root, "write-tree") not in (
            data["prior"],
            git(root, "rev-parse", tip + "^{tree}"),
        ):
            raise Conflict("Índice Git alterado durante a retomada.")
        git(root, "read-tree", tip)
        transaction.unlink()
        return True
    transaction.unlink()
    return False


def sync(
    records: Records,
    *,
    approve: str | None = None,
    resume: bool = False,
    pull: bool = False,
    route: Route | None = None,
    origin_private: set[UUID] | None = None,
) -> dict[str, Any]:
    if sum((approve is not None, resume, pull)) > 1:
        raise ValueError
    folder = records.private.parent
    with FileLock(str(folder / "records.lock"), timeout=wait_seconds.get(5)):
        config = json.loads(read_bytes(folder / "sync.json"))
        identity = route.identity(records) if route else records.project
        if config["project"] != identity:
            raise Conflict("Projeto incompatível.")
        queue = folder / "sync-approved"
        if (
            resume
            and route
            and not read_bytes(queue).decode().startswith(route.generation + ".")
        ):
            raise Conflict("Workspace approval expired.")
        recovered = recover_index(records)
        if recovered:
            build(database(records), records)
        if recovered and resume:
            (folder / "sync-approved").unlink(missing_ok=True)
            return {"commit": branch(records.shared.parent)[2], "recovered": True}
        state = branch(records.shared.parent)
        local: Files = {}
        private = set(origin_private or set())
        for path, m in records.validated_files():
            if m.metadata.visibility == "private":
                private.add(m.metadata.id)
            else:
                local[path.name] = read_bytes(path).decode()
        validate(records, local, private, False)
        before = tree(
            records.shared.parent,
            state[2],
            f"{MARKER} {route.ref}" if route else MARKER,
        )
        token = checksum([config, state, local])
        if route:
            token = route.generation + "." + token
        if not (approve or resume or pull):
            return {
                "review": token,
                **({"ref": route.ref} if route else {}),
                "remote": config["remote"],
                "diff": {
                    name: list(
                        unified_diff(
                            before.get(name, "").splitlines(),
                            text.splitlines(),
                            fromfile=name,
                            tofile=name,
                            lineterm="",
                        )
                    )
                    for name, text in local.items()
                    if before.get(name) != text
                },
            }
        if not pull:
            if (read_bytes(queue).decode() if resume else approve) != token:
                raise Conflict("Aprovação desatualizada.")
            atomic(queue, token.encode())
        tip = integrate(
            records, config["remote"], local, private, state, not pull, route
        )
        if not pull:
            queue.unlink()
    rebuild(records)
    return {"commit": tip}
