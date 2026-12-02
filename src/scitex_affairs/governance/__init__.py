"""Governance documents as text: validate, list, and build Word/PDF/web outputs.

Organizations keep their policies as Markdown files with YAML front matter
next to a ``governance.yaml``. This package contains no organization
content; it only reads such a directory (explicit path, or the SciTeX
local-state location ``.scitex/affairs/governance``).
"""

from ._build import (
    BUNDLE_INDEX,
    BUNDLE_SCHEMA_VERSION,
    build_bundle,
    build_docx,
    build_pdf,
    document_blocks,
    handbook_blocks,
)
from ._markdown import markdown_to_blocks
from ._model import (
    IMPLEMENTATIONS,
    STATUSES,
    VISIBILITIES,
    Category,
    GovernanceDocument,
    GovernanceSet,
    load_governance,
    resolve_root,
)

__all__ = [
    "BUNDLE_INDEX",
    "BUNDLE_SCHEMA_VERSION",
    "IMPLEMENTATIONS",
    "STATUSES",
    "VISIBILITIES",
    "Category",
    "GovernanceDocument",
    "GovernanceSet",
    "build_bundle",
    "build_docx",
    "build_pdf",
    "document_blocks",
    "handbook_blocks",
    "load_governance",
    "markdown_to_blocks",
    "resolve_root",
]
