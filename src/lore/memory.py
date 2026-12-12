"""Versioned memory contract, independent of storage and retrieval."""

import hashlib
import re
from typing import Annotated, Literal, Self
from uuid import UUID

import yaml
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from yaml.nodes import MappingNode, ScalarNode, SequenceNode
from yaml.tokens import AliasToken, AnchorToken, TagToken

MAX_BYTES = 256 * 1024
Text = Annotated[
    str, Field(min_length=1, max_length=1024, pattern=r"^[^\x00-\x1f\x7f]+$")
]


class Metadata(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    schema_version: Literal[1]
    id: UUID
    project: Text
    type: Literal["episodic", "semantic", "procedural", "decisional", "operational"]
    status: Literal["active", "superseded", "disputed", "expired", "invalidated"]
    visibility: Literal["private", "shared"] = "private"
    claim_kind: Literal["fact", "hypothesis", "decision"]
    author: Text
    created_at: AwareDatetime
    updated_at: AwareDatetime
    valid_from: AwareDatetime
    valid_until: AwareDatetime | None = None
    tags: tuple[Text, ...] = ()
    sources: tuple[Text, ...] = ()
    supersedes: tuple[UUID, ...] = ()

    @model_validator(mode="after")
    def validate_history(self) -> Self:
        for date in (
            self.created_at,
            self.updated_at,
            self.valid_from,
            self.valid_until,
        ):
            if date and date.utcoffset():
                raise ValueError("Use UTC.")
        if self.updated_at < self.created_at:
            raise ValueError("Revisão anterior à criação.")
        if self.valid_until and self.valid_until <= self.valid_from:
            raise ValueError("Intervalo inválido.")
        for source in self.sources:
            try:
                identifier = UUID(source)
            except ValueError:
                continue
            if identifier == self.id:
                raise ValueError("Autorreferência.")
        if self.id in self.supersedes:
            raise ValueError("Autorreferência.")
        return self


def parse_header(header: str) -> Metadata:
    if len(header.encode()) > 16384:
        raise ValueError("Cabeçalho muito grande.")
    # Only plain data. Reject duplicates before construction and disallow YAML graphs.
    for token in yaml.scan(header, Loader=yaml.SafeLoader):
        if isinstance(token, (AnchorToken, AliasToken, TagToken)):
            raise TypeError("Referência ou tag YAML inválida.")
    node = yaml.compose(header, Loader=yaml.SafeLoader)
    if not isinstance(node, MappingNode):
        raise TypeError("Cabeçalho inválido.")
    keys: set[str] = set()
    for key, value in node.value:
        if not isinstance(key, ScalarNode) or key.value in keys or key.value == "<<":
            raise ValueError("Chave inválida.")
        keys.add(key.value)
        if (
            key.value in ("created_at", "updated_at", "valid_from", "valid_until")
            and isinstance(value, ScalarNode)
            and not value.tag.endswith(":null")
            and not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)",
                value.value,
            )
        ):
            raise ValueError("Data UTC inválida.")
        if isinstance(value, SequenceNode):
            if not all(isinstance(item, ScalarNode) for item in value.value):
                raise ValueError("Lista inválida.")
        elif not isinstance(value, ScalarNode):
            raise TypeError("Valor inválido.")
    data = yaml.safe_load(header)
    if type(data.get("schema_version")) is not int:
        raise ValueError("Versão inválida.")
    return Metadata.model_validate(data)


class Memory(BaseModel):
    model_config = ConfigDict(frozen=True)
    metadata: Metadata
    body: str

    @classmethod
    def parse(cls, raw: bytes) -> Self:
        if len(raw) > MAX_BYTES or b"\0" in raw:
            raise ValueError("Tamanho ou codificação inválida.")
        text = raw.decode("utf-8").replace("\r\n", "\n")
        header, sep, body = text[4:].partition("\n---\n")
        if not text.startswith("---\n") or not sep:
            raise ValueError("Cabeçalho ausente.")
        try:
            metadata = parse_header(header)
        except (
            yaml.YAMLError,
            RecursionError,
            OverflowError,
            TypeError,
            AttributeError,
        ) as exc:
            raise ValueError("YAML inválido.") from exc
        body = body.strip() + "\n"
        if (
            not re.match(r"^# [^\n]*\S[^\n]*\n", body)
            or not body.partition("\n")[2].strip()
        ):
            raise ValueError("Título e conteúdo obrigatórios.")
        record = cls(metadata=metadata, body=body)
        record.render()
        return record

    def render(self) -> bytes:
        data = self.metadata.model_dump(mode="json")
        header = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)  # pyright: ignore[reportUnknownMemberType]
        output = f"---\n{header}---\n{self.body}".encode()
        if len(output) > MAX_BYTES or len(header.encode()) > 16384:
            raise ValueError("Registro normalizado muito grande.")
        return output

    @property
    def revision(self) -> str:
        return hashlib.sha256(self.render()).hexdigest()
