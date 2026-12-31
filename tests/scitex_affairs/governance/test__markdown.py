"""Tests for scitex_affairs.governance._markdown."""

import pytest

from scitex_affairs.config import ConfigError
from scitex_affairs.governance import markdown_to_blocks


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
