from pathlib import Path
from urllib.parse import urlsplit

import pytest
from markdown_it import MarkdownIt

SKILL = (
    Path(__file__).resolve().parents[2] / "src/scitex_affairs/_skills/scitex-affairs"
)
REFERENCES = SKILL / "references"
MARKDOWN = MarkdownIt().enable("table")


@pytest.mark.parametrize(
    ("filename", "expected_ids"),
    [
        ("lessons.md", [f"D{number:02}" for number in range(1, 56)]),
        ("ai-use-check.md", [str(number) for number in range(1, 10)]),
    ],
)
def test_checklist_rows_are_complete(filename, expected_ids):
    # Arrange
    document = (REFERENCES / "procurement" / filename).read_text(encoding="utf-8")

    # Act
    first_table = document.split("\n| ", 1)[1].split("\n\n", 1)[0]
    header, _, *entries = [
        [cell.strip() for cell in line.strip("| ").split("|")]
        for line in first_table.splitlines()
    ]
    row_details = [(row[0], len(row), all(row)) for row in entries]

    # Assert
    assert row_details == [(row_id, len(header), True) for row_id in expected_ids]


def test_procurement_references_are_linked_from_the_skill():
    # Arrange
    documents = [
        SKILL / "SKILL.md",
        REFERENCES / "procurement.md",
        REFERENCES / "procurement/lessons.md",
        REFERENCES / "procurement/ai-use-check.md",
    ]
    expected_links = {
        (documents[0], documents[1]),
        (documents[1], documents[2]),
        (documents[1], documents[3]),
        (documents[2], documents[3]),
        (documents[3], documents[2]),
    }

    # Act
    links = set()
    for document in documents:
        for token in MARKDOWN.parse(document.read_text(encoding="utf-8")):
            for child in token.children or ():
                if child.type == "link_open":
                    target = urlsplit(child.attrGet("href"))
                    if not target.scheme and not target.netloc and target.path:
                        links.add((document, (document.parent / target.path).resolve()))
    missing_links = expected_links.difference(links)
    broken_links = {link for link in links if not link[1].is_file()}

    # Assert
    assert missing_links | broken_links == set()
