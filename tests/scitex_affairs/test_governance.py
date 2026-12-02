from datetime import date

import pytest

from scitex_affairs.config import ConfigError
from scitex_affairs.governance import PublicPolicy, load_public_policies

_ENTRY = """\
  - slug: research-integrity
    language: en
    title: Research Integrity Policy
    approved_on: 2026-01-15
"""


def test_empty_manifest_ignores_unlisted_markdown(tmp_path):
    # Arrange
    manifest = tmp_path / "publications.yaml"
    manifest.write_text("schema_version: 1\npublications: []\n")
    public = tmp_path / "public"
    public.mkdir()
    (public / "draft.en.md").write_text("# Draft\n")

    # Act
    policies = load_public_policies(manifest)

    # Assert
    assert policies == ()


def test_manifest_loads_approved_markdown(tmp_path):
    # Arrange
    manifest = tmp_path / "publications.yaml"
    manifest.write_text("schema_version: 1\npublications:\n" + _ENTRY)
    public = tmp_path / "public"
    public.mkdir()
    (public / "research-integrity.en.md").write_text("# Research integrity\n")

    # Act
    policies = load_public_policies(manifest)

    # Assert
    assert policies == (
        PublicPolicy(
            "research-integrity",
            "en",
            "Research Integrity Policy",
            date(2026, 1, 15),
            "# Research integrity\n",
        ),
    )


@pytest.mark.parametrize("link_directory", [False, True])
def test_manifest_rejects_links_to_private_markdown(tmp_path, link_directory):
    # Arrange
    manifest = tmp_path / "publications.yaml"
    manifest.write_text("schema_version: 1\npublications:\n" + _ENTRY)
    private = tmp_path / "private"
    private.mkdir()
    document = private / "research-integrity.en.md"
    document.write_text("# Internal policy\n")
    public = tmp_path / "public"
    if link_directory:
        public.symlink_to(private, target_is_directory=True)
    else:
        public.mkdir()
        (public / document.name).symlink_to(document)

    # Act / Assert
    with pytest.raises(ConfigError, match="regular file inside public"):
        load_public_policies(manifest)


def test_manifest_rejects_path_traversal(tmp_path):
    # Arrange
    manifest = tmp_path / "publications.yaml"
    entry = _ENTRY.replace("slug: research-integrity", "slug: ../private/secret")
    manifest.write_text("schema_version: 1\npublications:\n" + entry)

    # Act / Assert
    with pytest.raises(ConfigError, match="slug must use lowercase URL words"):
        load_public_policies(manifest)
