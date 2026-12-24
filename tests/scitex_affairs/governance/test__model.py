"""Tests for scitex_affairs.governance._model."""

import pytest

from scitex_affairs.config import ConfigError
from scitex_affairs.governance import load_governance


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


def test_active_document_requires_approval_dates(tmp_path, write_governance):
    # Arrange
    root = write_governance(tmp_path / "gov", status="active")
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
