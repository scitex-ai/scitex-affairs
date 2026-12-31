"""Build outputs from a governance set: Word handbook, view-only PDF, web bundle.

The text files are the source of truth. The ``.docx`` is assembled with
scitex-msword (styles come from an optional template), the PDF is a
LibreOffice rendering of that ``.docx`` for viewing only, and the bundle is
a static directory (``index.json`` + one Markdown file per published
document) that a website reads without importing this package.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ..config import ConfigError
from ._markdown import markdown_to_blocks
from ._model import GovernanceDocument, GovernanceSet

BUNDLE_SCHEMA_VERSION = 1
BUNDLE_INDEX = "index.json"


def handbook_blocks(gov: GovernanceSet) -> list[dict[str, Any]]:
    """Every block of the handbook in reading order."""
    blocks: list[dict[str, Any]] = []
    cover = gov.config.get("cover_page", {})
    for key in ("kicker", "title", "subtitle"):
        if cover.get(key):
            blocks.append(_para(cover[key], gov.style(key)))
    if gov.cover.strip():
        blocks += _body(gov.cover, gov, "cover")
    blocks.append({"type": "page-break"})

    blocks.append(_para(gov.label("toc", "Contents"), gov.style("category")))
    for category, members in gov.by_category():
        blocks.append(_para(_category_line(gov, category), gov.style("toc_category")))
        for doc in members:
            blocks.append(_para(_document_line(doc), gov.style("toc_entry")))

    for category, members in gov.by_category():
        blocks.append({"type": "page-break"})
        blocks.append(_para(_category_line(gov, category), gov.style("category")))
        for index, doc in enumerate(members):
            if index:
                blocks.append({"type": "page-break"})
            blocks += document_blocks(doc, gov)
    return blocks


def document_blocks(
    doc: GovernanceDocument, gov: GovernanceSet
) -> list[dict[str, Any]]:
    """Blocks for one document: heading, optional metadata line, body."""
    blocks = [_para(_document_line(doc), gov.style("document"))]
    meta_formats = gov.label("document_meta", {})
    if doc.kind in meta_formats:
        status_labels = gov.label("status", {})
        effective = (
            doc.effective_date.isoformat()
            if doc.effective_date
            else gov.label("effective_pending", "")
        )
        line = meta_formats[doc.kind].format(
            version=doc.version,
            status_label=status_labels.get(doc.status, ""),
            effective_label=effective,
            owner=doc.owner,
        )
        blocks.append(_para(line, gov.style("meta")))
    return blocks + _body(doc.body, gov, str(doc.path))


def build_docx(gov: GovernanceSet, output: str | Path) -> Path:
    """Write the handbook as ``.docx`` through scitex-msword."""
    try:
        import scitex_msword
    except ImportError as exc:
        raise ConfigError(
            "building .docx needs scitex-msword: "
            "pip install 'scitex-affairs[governance]'"
        ) from exc
    template = gov.config["docx"].get("template")
    template_path = None
    if template is not None:
        template_path = (gov.root / template).resolve()
        if gov.root not in template_path.parents or not template_path.is_file():
            raise ConfigError(f"docx template not found inside {gov.root}: {template}")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    document = {
        "blocks": handbook_blocks(gov),
        "metadata": {"title": gov.title, "language": gov.language},
    }
    return scitex_msword.save_docx(document, output, template_path=template_path)


def build_pdf(docx_path: str | Path, output_dir: str | Path) -> Path:
    """Render a view-only PDF from a built ``.docx`` with headless LibreOffice."""
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if office is None:
        raise ConfigError("PDF rendering needs LibreOffice (soffice) on PATH")
    docx_path = Path(docx_path).resolve()
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(
        [
            office,
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(output_dir),
            str(docx_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    pdf = output_dir / f"{docx_path.stem}.pdf"
    if completed.returncode != 0 or not pdf.is_file():
        raise ConfigError(
            f"LibreOffice failed ({completed.returncode}): {completed.stderr.strip()}"
        )
    return pdf


def build_bundle(gov: GovernanceSet, output_dir: str | Path) -> Path:
    """Write the static website bundle containing only published documents.

    ``output_dir`` must not exist, be empty, or hold a previous bundle
    (identified by its ``index.json``); anything else is refused so a wrong
    path never gets overwritten.
    """
    output_dir = Path(output_dir)
    if output_dir.exists():
        contents = list(output_dir.iterdir())
        if contents and not (output_dir / BUNDLE_INDEX).is_file():
            raise ConfigError(
                f"refusing to overwrite non-bundle directory {output_dir}"
            )
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    entries = []
    for doc in gov.documents:
        if not doc.published:
            continue
        name = f"{doc.slug}.{doc.language}.md"
        (output_dir / name).write_text(doc.body, encoding="utf-8")
        entries.append(
            {
                "id": doc.id,
                "slug": doc.slug,
                "language": doc.language,
                "title": doc.title,
                "category": doc.category,
                "version": doc.version,
                "approved_on": doc.approved_on.isoformat() if doc.approved_on else None,
                "effective_date": doc.effective_date.isoformat()
                if doc.effective_date
                else None,
                "summary": doc.summary,
                "path": name,
            }
        )
    index = {"schema_version": BUNDLE_SCHEMA_VERSION, "documents": entries}
    (output_dir / BUNDLE_INDEX).write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return output_dir


def _body(text: str, gov: GovernanceSet, where: str) -> list[dict[str, Any]]:
    return markdown_to_blocks(
        text,
        section_style=gov.style("section"),
        body_style=gov.style("body"),
        where=where,
    )


def _para(text: str, style: str) -> dict[str, Any]:
    return {"type": "paragraph", "text": text, "style": style}


def _category_line(gov: GovernanceSet, category) -> str:
    return gov.label("category_format", "{code}  /  {title}").format(
        code=category.code, title=category.title
    )


def _document_line(doc: GovernanceDocument) -> str:
    return f"{doc.id}  {doc.title}"
