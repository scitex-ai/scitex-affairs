"""Shared fixtures: a small two-document governance source tree."""

import pytest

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
    pytest.importorskip("scitex_msword")
    docx = pytest.importorskip("docx")
    return docx.Document(str(build_docx(draft, tmp_path / "out" / "handbook.docx")))


@pytest.fixture
def write_governance():
    return _write
