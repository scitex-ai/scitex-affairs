"""Load an organization's approved policies from an external publication manifest."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml
from scitex_config._ecosystem import local_state

from .config import PACKAGE_SHORT, ConfigError

MANIFEST_ENV = "SCITEX_AFFAIRS_GOVERNANCE_MANIFEST"

_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_LANGUAGE = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*")


@dataclass(frozen=True, slots=True)
class PublicPolicy:
    """Approved Markdown and its website metadata."""

    slug: str
    language: str
    title: str
    approved_on: date
    markdown: str


def load_public_policies(
    manifest: str | Path | None = None,
) -> tuple[PublicPolicy, ...]:
    """Read explicitly listed policies in manifest order.

    The manifest and its sibling `public/` directory are supplied by the
    organization. Resolution follows the explicit path,
    `SCITEX_AFFAIRS_GOVERNANCE_MANIFEST`, and shared SciTeX local state.
    An empty publication list returns an empty tuple.
    """
    source = manifest if manifest is not None else os.environ.get(MANIFEST_ENV)
    path = (
        Path(source).expanduser()
        if source
        else local_state.path(PACKAGE_SHORT, "governance", "publications.yaml")
    )
    try:
        path = path.resolve(strict=True)
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, RuntimeError, UnicodeError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read publication manifest {path}: {exc}") from exc

    version = config.get("schema_version") if isinstance(config, Mapping) else None
    if type(version) is not int or version != 1:
        raise ConfigError("publication manifest must have schema_version 1")

    entries = config.get("publications")
    if not isinstance(entries, list):
        raise ConfigError("publications must be a list")

    public_dir = path.parent / "public"
    policies = {}
    for index, entry in enumerate(entries):
        policy = _read_policy(entry, public_dir, f"publications[{index}]")
        key = (policy.slug, policy.language.lower())
        if key in policies:
            raise ConfigError(f"duplicate publication {policy.slug}/{policy.language}")
        policies[key] = policy
    return tuple(policies.values())


def _read_policy(entry: object, public_dir: Path, where: str) -> PublicPolicy:
    """Validate one record and read its Markdown from the public directory."""
    if not isinstance(entry, Mapping):
        raise ConfigError(f"{where} must be a mapping")
    slug = entry.get("slug")
    if not isinstance(slug, str) or not _SLUG.fullmatch(slug):
        raise ConfigError(f"{where}.slug must use lowercase URL words")
    language = entry.get("language")
    if not isinstance(language, str) or not _LANGUAGE.fullmatch(language):
        raise ConfigError(f"{where}.language must be a language tag")
    title = entry.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ConfigError(f"{where}.title must be a non-empty string")
    approved_on = entry.get("approved_on")
    if isinstance(approved_on, str) and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}", approved_on
    ):
        try:
            approved_on = date.fromisoformat(approved_on)
        except ValueError as exc:
            raise ConfigError(f"{where}.approved_on must be a YYYY-MM-DD date") from exc
    if type(approved_on) is not date:
        raise ConfigError(f"{where}.approved_on must be a YYYY-MM-DD date")

    path = public_dir / f"{slug}.{language}.md"
    if public_dir.is_symlink() or path.is_symlink():
        raise ConfigError(f"{where} must reference a regular file inside public/")
    if not path.is_file():
        raise ConfigError(f"missing public policy {path.name}")
    try:
        markdown = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ConfigError(f"cannot read public policy {path.name}: {exc}") from exc
    if not markdown.strip():
        raise ConfigError(f"public policy {path.name} is empty")
    return PublicPolicy(slug, language, title.strip(), approved_on, markdown)
