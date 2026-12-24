"""Tests for scitex_affairs.governance._build."""

import json

import pytest

from scitex_affairs.config import ConfigError
from scitex_affairs.governance import build_bundle


def test_handbook_starts_with_cover(blocks):
    # Arrange
    first = blocks[:2]
    # Act
    texts = [b["text"] for b in first]
    # Assert
    assert texts == ["GOVERNANCE", "Example Co. Policies"]


def test_handbook_renders_policy_meta_line(blocks):
    # Arrange
    texts = [b.get("text") for b in blocks]
    # Act
    found = "Version 1 (draft) | Effective: on approval" in texts
    # Assert
    assert found


def test_handbook_breaks_pages_between_sections(blocks):
    # Arrange
    kinds = [b["type"] for b in blocks]
    # Act
    breaks = kinds.count("page-break")
    # Assert
    assert breaks == 3


def test_draft_bundle_is_empty(draft, tmp_path):
    # Arrange
    out = tmp_path / "bundle"
    # Act
    index = json.loads((build_bundle(draft, out) / "index.json").read_text())
    # Assert
    assert index == {"schema_version": 1, "documents": []}


def test_active_bundle_lists_public_document(active_bundle):
    # Arrange
    index = json.loads((active_bundle / "index.json").read_text())
    # Act
    entries = [(d["id"], d["effective_date"]) for d in index["documents"]]
    # Assert
    assert entries == [("SEC-001", "2026-02-01")]


def test_active_bundle_holds_only_published_files(active_bundle):
    # Arrange
    expected = ["index.json", "information-security.en.md"]
    # Act
    names = sorted(p.name for p in active_bundle.iterdir())
    # Assert
    assert names == expected


def test_bundle_refuses_to_overwrite_unrelated_directory(draft, tmp_path):
    # Arrange
    target = tmp_path / "important"
    target.mkdir()
    (target / "keep.txt").write_text("x")
    # Act
    # Assert
    with pytest.raises(ConfigError, match="non-bundle directory"):
        build_bundle(draft, target)


def test_docx_uses_configured_document_style(built_docx):
    # Arrange
    styled = {(p.style.name, p.text) for p in built_docx.paragraphs}
    # Act
    found = ("Heading 2", "SEC-001  Information Security Policy") in styled
    # Assert
    assert found


def test_docx_uses_configured_section_style(built_docx):
    # Arrange
    styled = {(p.style.name, p.text) for p in built_docx.paragraphs}
    # Act
    found = ("Heading 3", "Article 1 Purpose") in styled
    # Assert
    assert found


def test_docx_table_header_is_bold(built_docx):
    # Arrange
    cell = built_docx.tables[0].cell(0, 0)
    # Act
    bold = cell.paragraphs[0].runs[0].bold
    # Assert
    assert bold is True
