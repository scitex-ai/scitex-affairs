import json

import pytest

from scitex_affairs.config import ConfigError
from scitex_affairs.governance import (
    build_bundle,
    build_docx,
    handbook_blocks,
    load_governance,
    markdown_to_blocks,
)

_CONFIG = """\
schema_version: 1
title: Example Co. Policies
language: en
documents: [policies, appendices]
categories:
  - {code: SEC, title: Security}
  - {code: APP, title: Appendices}
cover_page:
  kicker: GOVERNANCE
  title: Example Co. Policies
labels:
  toc: Contents
  document_meta:
    policy: "Version {version}{status_label} | Effective: {effective_label}"
  status: {draft: " (draft)", active: ""}
  effective_pending: on approval
docx:
  styles:
    kicker: Normal
    title: Title
    subtitle: Subtitle
    category: Heading 1
    document: Heading 2
    meta: Normal
    section: Heading 3
    body: Normal
    toc_category: Normal
    toc_entry: Normal
"""

_POLICY = """\
---
id: SEC-001
title: Information Security Policy
kind: policy
category: SEC
version: 1
status: {status}
visibility: public
slug: information-security
owner: Chief Executive
review_cycle: annual
implementation: partial
approved_on: {approved}
effective_date: {effective}
---

## Article 1 Purpose

Protect **confidentiality** and integrity.

| Principle | Requirement |
|---|---|
| **Least privilege** | Grant only what is needed. |
"""

_APPENDIX = """\
---
id: APP-001
title: Approval Record
kind: appendix
category: APP
version: 1
status: draft
visibility: internal
owner: Chief Executive
review_cycle: on change
implementation: planned
---

Blank template.

- First item
- Second item
"""


def _write(root, status="draft", approved="null", effective="null"):
    (root / "policies").mkdir(parents=True)
    (root / "appendices").mkdir()
    (root / "governance.yaml").write_text(_CONFIG, encoding="utf-8")
    policy = _POLICY.format(status=status, approved=approved, effective=effective)
    (root / "policies" / "SEC-001.md").write_text(policy, encoding="utf-8")
    (root / "appendices" / "APP-001.md").write_text(_APPENDIX, encoding="utf-8")
    return root


@pytest.fixture
def draft_root(tmp_path):
    return _write(tmp_path / "draft")


@pytest.fixture
def active_root(tmp_path):
    return _write(tmp_path / "active", "active", "2026-01-10", "2026-02-01")


@pytest.fixture
def draft(draft_root):
    return load_governance(draft_root)


@pytest.fixture
def blocks(draft):
    return handbook_blocks(draft)


@pytest.fixture
def active_bundle(active_root, tmp_path):
    return build_bundle(load_governance(active_root), tmp_path / "bundle")


@pytest.fixture
def markdown_blocks():
    text = (
        "## Art. 1\n\nSome **bold** text.\n\n| A | B |\n|---|---|\n| x | y |\n\n- one\n"
    )
    return markdown_to_blocks(
        text, section_style="Article", body_style="Normal", where="t"
    )


@pytest.fixture
def built_docx(draft, tmp_path):
    docx = pytest.importorskip("docx")
    return docx.Document(str(build_docx(draft, tmp_path / "out" / "handbook.docx")))


def test_load_orders_documents_by_category(draft):
    # Arrange
    expected = ["SEC-001", "APP-001"]
    # Act
    ids = [d.id for d in draft.documents]
    # Assert
    assert ids == expected


def test_load_reads_front_matter_metadata(draft):
    # Arrange
    policy = draft.documents[0]
    # Act
    record = policy.metadata()
    # Assert
    assert (record["version"], record["visibility"], record["language"]) == (
        "1",
        "public",
        "en",
    )


def test_draft_document_is_not_published(draft):
    # Arrange
    policy = draft.documents[0]
    # Act
    published = policy.published
    # Assert
    assert published is False


def test_active_document_requires_approval_dates(tmp_path):
    # Arrange
    root = _write(tmp_path / "gov", status="active")
    # Act
    # Assert
    with pytest.raises(ConfigError, match="approved_on and effective_date"):
        load_governance(root)


def test_unknown_front_matter_key_is_rejected(draft_root):
    # Arrange
    path = draft_root / "policies" / "SEC-001.md"
    path.write_text(
        path.read_text().replace("kind: policy", "kind: policy\nsecret: x"),
        encoding="utf-8",
    )
    # Act
    # Assert
    with pytest.raises(ConfigError, match="unknown keys"):
        load_governance(draft_root)


def test_file_name_must_match_document_id(draft_root):
    # Arrange
    (draft_root / "policies" / "SEC-001.md").rename(
        draft_root / "policies" / "SEC-002.md"
    )
    # Act
    # Assert
    with pytest.raises(ConfigError, match="file name must be SEC-001.md"):
        load_governance(draft_root)


def test_markdown_section_heading_uses_section_style(markdown_blocks):
    # Arrange
    expected = {"type": "heading", "level": 2, "text": "Art. 1", "style": "Article"}
    # Act
    heading = markdown_blocks[0]
    # Assert
    assert heading == expected


def test_markdown_bold_becomes_bold_run(markdown_blocks):
    # Arrange
    paragraph = markdown_blocks[1]
    # Act
    runs = paragraph["runs"]
    # Assert
    assert runs == [
        {"text": "Some "},
        {"text": "bold", "bold": True},
        {"text": " text."},
    ]


def test_markdown_table_keeps_header_and_cells(markdown_blocks):
    # Arrange
    table = markdown_blocks[2]
    # Act
    rows = table["rows"]
    # Assert
    assert (table["header"], rows) == (
        True,
        [[[{"text": "A"}], [{"text": "B"}]], [[{"text": "x"}], [{"text": "y"}]]],
    )


def test_markdown_list_becomes_list_items(markdown_blocks):
    # Arrange
    expected = {"type": "list-item", "list_type": "bullet", "text": "one"}
    # Act
    item = markdown_blocks[3]
    # Assert
    assert item == expected


@pytest.mark.parametrize("text", ["# Title\n", "```\ncode\n```\n", "> quote\n"])
def test_markdown_rejects_unsupported_elements(text):
    # Arrange
    styles = {"section_style": "A", "body_style": "N"}
    # Act
    # Assert
    with pytest.raises(ConfigError):
        markdown_to_blocks(text, where="t", **styles)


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
