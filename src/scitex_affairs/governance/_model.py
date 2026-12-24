"""Load and validate an organization's governance documents from text files.

Layout of a governance source directory (supplied by the organization)::

    governance.yaml        handbook metadata, categories, labels, docx styles
    cover.md               optional cover body (Markdown)
    <dir>/<ID>.md          one document per file, YAML front matter + body

The directories that hold documents are listed in ``governance.yaml``
under ``documents``. Every document must carry the full front matter
schema; unknown keys are rejected so the metadata stays machine-readable.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from scitex_config._ecosystem import local_state

from ..config import PACKAGE_SHORT, ConfigError

SCHEMA_VERSION = 1
SOURCE_NAME = "governance.yaml"

STATUSES = ("draft", "active", "retired")
VISIBILITIES = ("public", "restricted", "internal")
IMPLEMENTATIONS = ("planned", "partial", "implemented")

_ID = re.compile(r"[A-Z][A-Z0-9]*-[0-9]+")
_CODE = re.compile(r"[A-Z][A-Z0-9]*")
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_LANGUAGE = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*")
_FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.DOTALL)

_REQUIRED_KEYS = {
    "id",
    "title",
    "kind",
    "category",
    "version",
    "status",
    "visibility",
    "owner",
    "review_cycle",
    "implementation",
}
_OPTIONAL_KEYS = {"approved_on", "effective_date", "slug", "language", "summary"}

_STYLE_KEYS = (
    "kicker",
    "title",
    "subtitle",
    "category",
    "document",
    "meta",
    "section",
    "body",
    "toc_category",
    "toc_entry",
)


@dataclass(frozen=True, slots=True)
class Category:
    code: str
    title: str


@dataclass(frozen=True, slots=True)
class GovernanceDocument:
    """One policy, rule or appendix: metadata plus its Markdown body."""

    id: str
    title: str
    kind: str
    category: str
    version: str
    status: str
    visibility: str
    owner: str
    review_cycle: str
    implementation: str
    language: str
    body: str
    path: Path
    approved_on: date | None = None
    effective_date: date | None = None
    slug: str | None = None
    summary: str | None = None

    @property
    def published(self) -> bool:
        """Whether the document may appear on a public website."""
        return self.status == "active" and self.visibility == "public"

    def metadata(self) -> dict[str, Any]:
        """Front-matter fields as JSON-compatible values."""
        return {
            "id": self.id,
            "title": self.title,
            "kind": self.kind,
            "category": self.category,
            "version": self.version,
            "status": self.status,
            "visibility": self.visibility,
            "owner": self.owner,
            "review_cycle": self.review_cycle,
            "implementation": self.implementation,
            "language": self.language,
            "approved_on": _iso(self.approved_on),
            "effective_date": _iso(self.effective_date),
            "slug": self.slug,
            "summary": self.summary,
        }


@dataclass(frozen=True, slots=True)
class GovernanceSet:
    """A validated handbook: its configuration and ordered documents."""

    root: Path
    title: str
    language: str
    categories: tuple[Category, ...]
    documents: tuple[GovernanceDocument, ...]
    config: Mapping[str, Any] = field(repr=False)
    cover: str = ""

    def by_category(self) -> list[tuple[Category, list[GovernanceDocument]]]:
        """Documents grouped in category order, empty categories omitted."""
        groups = []
        for category in self.categories:
            members = [d for d in self.documents if d.category == category.code]
            if members:
                groups.append((category, members))
        return groups

    def style(self, key: str) -> str:
        return self.config["docx"]["styles"][key]

    def label(self, key: str, default: Any = "") -> Any:
        return self.config.get("labels", {}).get(key, default)


def resolve_root(root: str | Path | None = None) -> Path:
    """Return the governance source directory.

    An explicit path wins; otherwise the shared SciTeX local-state resolver
    picks ``<project>/.scitex/affairs/governance`` or
    ``$SCITEX_DIR/affairs/governance``.
    """
    path = (
        Path(root).expanduser()
        if root is not None
        else local_state.path(PACKAGE_SHORT, "governance")
    )
    try:
        return path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ConfigError(f"governance directory not found: {path}") from exc


def load_governance(root: str | Path | None = None) -> GovernanceSet:
    """Read ``governance.yaml`` and every listed document, validating all."""
    base = resolve_root(root)
    config = _read_yaml(base / SOURCE_NAME)
    if config.get("schema_version") != SCHEMA_VERSION:
        raise ConfigError(f"{SOURCE_NAME} must have schema_version {SCHEMA_VERSION}")
    title = _text(config.get("title"), f"{SOURCE_NAME}.title")
    language = config.get("language")
    if not isinstance(language, str) or not _LANGUAGE.fullmatch(language):
        raise ConfigError(f"{SOURCE_NAME}.language must be a language tag")
    categories = _categories(config.get("categories"))
    _check_docx_config(config)

    codes = {c.code for c in categories}
    documents = []
    seen: dict[str, Path] = {}
    for directory in _document_dirs(base, config.get("documents")):
        for path in sorted(directory.glob("*.md")):
            document = _read_document(path, language, codes)
            if document.id in seen:
                raise ConfigError(
                    f"duplicate document id {document.id}: "
                    f"{seen[document.id]} and {path}"
                )
            seen[document.id] = path
            documents.append(document)
    if not documents:
        raise ConfigError(f"no documents found under {base}")

    order = {c.code: i for i, c in enumerate(categories)}
    documents.sort(key=lambda d: (order[d.category], _id_key(d.id)))

    cover = ""
    if config.get("cover") is not None:
        cover_path = _inside(base, config["cover"], f"{SOURCE_NAME}.cover")
        cover = cover_path.read_text(encoding="utf-8")
    return GovernanceSet(
        base, title, language, categories, tuple(documents), config, cover
    )


def _read_document(path: Path, language: str, codes: set[str]) -> GovernanceDocument:
    where = str(path)
    match = _FRONT_MATTER.match(path.read_text(encoding="utf-8"))
    if not match:
        raise ConfigError(f"{where}: missing YAML front matter")
    try:
        meta = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{where}: invalid front matter: {exc}") from exc
    if not isinstance(meta, Mapping):
        raise ConfigError(f"{where}: front matter must be a mapping")
    missing = _REQUIRED_KEYS - meta.keys()
    if missing:
        raise ConfigError(f"{where}: missing keys {sorted(missing)}")
    unknown = meta.keys() - _REQUIRED_KEYS - _OPTIONAL_KEYS
    if unknown:
        raise ConfigError(f"{where}: unknown keys {sorted(unknown)}")

    doc_id = meta["id"]
    if not isinstance(doc_id, str) or not _ID.fullmatch(doc_id):
        raise ConfigError(f"{where}: id must look like ABC-001")
    if path.stem != doc_id:
        raise ConfigError(f"{where}: file name must be {doc_id}.md")
    if meta["category"] not in codes:
        raise ConfigError(f"{where}: unknown category {meta['category']!r}")
    _choice(meta["status"], STATUSES, f"{where}: status")
    _choice(meta["visibility"], VISIBILITIES, f"{where}: visibility")
    _choice(meta["implementation"], IMPLEMENTATIONS, f"{where}: implementation")
    version = meta["version"]
    if type(version) not in (int, str) or not str(version).strip():
        raise ConfigError(f"{where}: version must be a number or string")

    approved_on = _date(meta.get("approved_on"), f"{where}: approved_on")
    effective_date = _date(meta.get("effective_date"), f"{where}: effective_date")
    if meta["status"] == "active" and (approved_on is None or effective_date is None):
        raise ConfigError(
            f"{where}: active documents need approved_on and effective_date"
        )

    doc_language = meta.get("language", language)
    if not isinstance(doc_language, str) or not _LANGUAGE.fullmatch(doc_language):
        raise ConfigError(f"{where}: language must be a language tag")
    slug = meta.get("slug")
    if slug is not None and (not isinstance(slug, str) or not _SLUG.fullmatch(slug)):
        raise ConfigError(f"{where}: slug must use lowercase URL words")
    if meta["visibility"] == "public" and slug is None:
        raise ConfigError(f"{where}: public documents need a slug")

    body = match.group(2).strip("\n") + "\n"
    if not body.strip():
        raise ConfigError(f"{where}: body is empty")
    return GovernanceDocument(
        id=doc_id,
        title=_text(meta["title"], f"{where}: title"),
        kind=_text(meta["kind"], f"{where}: kind"),
        category=meta["category"],
        version=str(version).strip(),
        status=meta["status"],
        visibility=meta["visibility"],
        owner=_text(meta["owner"], f"{where}: owner"),
        review_cycle=_text(meta["review_cycle"], f"{where}: review_cycle"),
        implementation=meta["implementation"],
        language=doc_language,
        body=body,
        path=path,
        approved_on=approved_on,
        effective_date=effective_date,
        slug=slug,
        summary=None
        if meta.get("summary") is None
        else _text(meta["summary"], f"{where}: summary"),
    )


def _categories(raw: object) -> tuple[Category, ...]:
    if not isinstance(raw, list) or not raw:
        raise ConfigError(f"{SOURCE_NAME}.categories must be a non-empty list")
    result = []
    for index, entry in enumerate(raw):
        where = f"{SOURCE_NAME}.categories[{index}]"
        if not isinstance(entry, Mapping):
            raise ConfigError(f"{where} must be a mapping")
        code = entry.get("code")
        if not isinstance(code, str) or not _CODE.fullmatch(code):
            raise ConfigError(f"{where}.code must be upper-case letters")
        result.append(Category(code, _text(entry.get("title"), f"{where}.title")))
    if len({c.code for c in result}) != len(result):
        raise ConfigError(f"{SOURCE_NAME}.categories has duplicate codes")
    return tuple(result)


def _check_docx_config(config: Mapping[str, Any]) -> None:
    docx = config.get("docx")
    if not isinstance(docx, Mapping):
        raise ConfigError(f"{SOURCE_NAME}.docx must be a mapping")
    styles = docx.get("styles")
    if not isinstance(styles, Mapping):
        raise ConfigError(f"{SOURCE_NAME}.docx.styles must be a mapping")
    missing = [key for key in _STYLE_KEYS if not isinstance(styles.get(key), str)]
    if missing:
        raise ConfigError(f"{SOURCE_NAME}.docx.styles is missing {missing}")
    labels = config.get("labels", {})
    if not isinstance(labels, Mapping):
        raise ConfigError(f"{SOURCE_NAME}.labels must be a mapping")


def _document_dirs(base: Path, raw: object) -> list[Path]:
    if not isinstance(raw, list) or not raw:
        raise ConfigError(f"{SOURCE_NAME}.documents must list document directories")
    dirs = []
    for index, entry in enumerate(raw):
        path = _inside(base, entry, f"{SOURCE_NAME}.documents[{index}]")
        if not path.is_dir():
            raise ConfigError(f"document directory not found: {path}")
        dirs.append(path)
    return dirs


def _inside(base: Path, relative: object, where: str) -> Path:
    if not isinstance(relative, str) or not relative:
        raise ConfigError(f"{where} must be a relative path")
    path = (base / relative).resolve()
    if base not in path.parents and path != base:
        raise ConfigError(f"{where} must stay inside {base}")
    if not path.exists():
        raise ConfigError(f"{where} not found: {path}")
    return path


def _read_yaml(path: Path) -> Mapping[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, Mapping):
        raise ConfigError(f"{path} must be a mapping")
    return data


def _text(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where} must be a non-empty string")
    return value.strip()


def _choice(value: object, allowed: tuple[str, ...], where: str) -> None:
    if value not in allowed:
        raise ConfigError(f"{where} must be one of {list(allowed)}")


def _date(value: object, where: str) -> date | None:
    if value is None:
        return None
    if type(value) is date:
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise ConfigError(f"{where} must be a YYYY-MM-DD date")


def _iso(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


def _id_key(doc_id: str) -> tuple[str, int]:
    prefix, number = doc_id.rsplit("-", 1)
    return prefix, int(number)
