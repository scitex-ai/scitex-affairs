"""Convert the restricted Markdown used by governance documents into blocks.

Supported syntax: ``##`` section headings, paragraphs (with ``**bold**``,
``*italic*``, inline code, links rendered as their text and hard line
breaks), pipe tables with a header row, and bullet/numbered lists.
Anything else raises ``ConfigError`` so a document never renders silently
incomplete.

Blocks follow the scitex-msword writer schema
(``{"type": "heading" | "paragraph" | "table" | "list-item", ...}``).
"""

from __future__ import annotations

from typing import Any

from markdown_it import MarkdownIt
from markdown_it.token import Token

from ..config import ConfigError

_PARSER = MarkdownIt("commonmark").enable("table")


def markdown_to_blocks(
    text: str, *, section_style: str, body_style: str, where: str
) -> list[dict[str, Any]]:
    """Parse ``text`` into scitex-msword blocks."""
    tokens = _PARSER.parse(text)
    blocks: list[dict[str, Any]] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        kind = token.type
        if kind == "heading_open":
            if token.tag != "h2":
                raise ConfigError(f"{where}: only '##' headings are allowed in a body")
            runs = _runs(tokens[i + 1], where)
            blocks.append(
                {
                    "type": "heading",
                    "level": 2,
                    "text": _plain(runs),
                    "style": section_style,
                }
            )
            i += 3
        elif kind == "paragraph_open":
            runs = _runs(tokens[i + 1], where)
            blocks.append(
                {
                    "type": "paragraph",
                    "text": _plain(runs),
                    "runs": runs,
                    "style": body_style,
                }
            )
            i += 3
        elif kind == "table_open":
            end = _close_index(tokens, i, "table_close")
            blocks.append(_table(tokens[i + 1 : end], where))
            i = end + 1
        elif kind in ("bullet_list_open", "ordered_list_open"):
            end = _close_index(tokens, i, kind.replace("_open", "_close"))
            list_type = "bullet" if kind.startswith("bullet") else "numbered"
            blocks.extend(_list_items(tokens[i + 1 : end], list_type, where))
            i = end + 1
        else:
            raise ConfigError(f"{where}: unsupported Markdown element {kind!r}")
    return blocks


def _close_index(tokens: list[Token], start: int, close: str) -> int:
    depth = 0
    opener = tokens[start].type
    for j in range(start, len(tokens)):
        if tokens[j].type == opener:
            depth += 1
        elif tokens[j].type == close:
            depth -= 1
            if depth == 0:
                return j
    raise ConfigError(f"unterminated {opener}")


def _table(tokens: list[Token], where: str) -> dict[str, Any]:
    rows: list[list[list[dict[str, Any]]]] = []
    row: list[list[dict[str, Any]]] = []
    for token in tokens:
        if token.type == "tr_open":
            row = []
        elif token.type == "inline":
            row.append(_runs(token, where))
        elif token.type == "tr_close":
            rows.append(row)
    widths = {len(r) for r in rows}
    if len(widths) != 1:
        raise ConfigError(f"{where}: table rows have different widths")
    return {"type": "table", "header": True, "rows": rows}


def _list_items(
    tokens: list[Token], list_type: str, where: str
) -> list[dict[str, Any]]:
    items = []
    for token in tokens:
        if token.type in ("bullet_list_open", "ordered_list_open"):
            raise ConfigError(f"{where}: nested lists are not supported")
        if token.type == "inline":
            items.append(
                {
                    "type": "list-item",
                    "list_type": list_type,
                    "text": _plain(_runs(token, where)),
                }
            )
    return items


def _runs(inline: Token, where: str) -> list[dict[str, Any]]:
    """Flatten inline children into formatted text runs."""
    if inline.type != "inline":
        raise ConfigError(f"{where}: expected inline content")
    runs: list[dict[str, Any]] = []
    bold = italic = False
    for child in inline.children or []:
        kind = child.type
        if kind == "strong_open":
            bold = True
        elif kind == "strong_close":
            bold = False
        elif kind == "em_open":
            italic = True
        elif kind == "em_close":
            italic = False
        elif kind in ("text", "code_inline"):
            _append(runs, child.content, bold, italic)
        elif kind == "softbreak":
            continue
        elif kind == "hardbreak":
            _append(runs, "\n", bold, italic)
        elif kind in ("link_open", "link_close"):
            continue
        else:
            raise ConfigError(f"{where}: unsupported inline element {kind!r}")
    return runs


def _append(runs: list[dict[str, Any]], text: str, bold: bool, italic: bool) -> None:
    if not text:
        return
    if (
        runs
        and runs[-1].get("bold", False) == bold
        and runs[-1].get("italic", False) == italic
    ):
        runs[-1]["text"] += text
        return
    run: dict[str, Any] = {"text": text}
    if bold:
        run["bold"] = True
    if italic:
        run["italic"] = True
    runs.append(run)


def _plain(runs: list[dict[str, Any]]) -> str:
    return "".join(run["text"] for run in runs)
