"""Fast installed-CLI smoke checks."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.smoke
def test_module_cli_validates_example_configuration():
    """The module entry point validates a complete YAML document."""

    # Arrange
    example = Path(__file__).parents[2] / "examples" / "example.yaml"
    command = [
        sys.executable,
        "-m",
        "scitex_affairs",
        "config",
        "validate",
        "--config",
        str(example),
    ]
    # Act
    completed = subprocess.run(command, check=False, capture_output=True, text=True)
    # Assert
    assert completed.returncode == 0, completed.stderr


def _write_governance(governance: Path) -> Path:
    """Write a one-document governance source tree under ``governance``."""
    (governance / "policies").mkdir(parents=True)
    (governance / "governance.yaml").write_text(
        "schema_version: 1\n"
        "title: Example\n"
        "language: en\n"
        "documents: [policies]\n"
        "categories: [{code: QMS, title: Quality}]\n"
        "docx:\n"
        "  styles: {kicker: Normal, title: Title, subtitle: Subtitle,\n"
        "    category: Heading 1, document: Heading 2, meta: Normal,\n"
        "    section: Heading 3, body: Normal, toc_category: Normal,\n"
        "    toc_entry: Normal}\n",
        encoding="utf-8",
    )
    (governance / "policies" / "QMS-001.md").write_text(
        "---\nid: QMS-001\ntitle: Quality policy\nkind: policy\n"
        "category: QMS\nversion: 1\nstatus: draft\nvisibility: internal\n"
        "owner: CEO\nreview_cycle: annual\nimplementation: planned\n---\n\n"
        "## Article 1\n\nText.\n",
        encoding="utf-8",
    )
    return governance


@pytest.mark.smoke
def test_governance_list_uses_scitex_user_directory(tmp_path):
    """The CLI reads governance text files from the SciTeX user root."""
    # Arrange
    _write_governance(tmp_path / "scitex" / "affairs" / "governance")
    env = dict(os.environ, SCITEX_DIR=str(tmp_path / "scitex"))
    command = [sys.executable, "-m", "scitex_affairs", "governance", "list", "--json"]
    # Act
    completed = subprocess.run(
        command, cwd=tmp_path, env=env, check=True, capture_output=True, text=True
    )
    # Assert
    assert [r["id"] for r in json.loads(completed.stdout)] == ["QMS-001"]


def _build(root: Path, *extra: str) -> subprocess.CompletedProcess:
    command = [sys.executable, "-m", "scitex_affairs", "governance", "build"]
    command += ["--root", str(root), *extra]
    return subprocess.run(command, check=False, capture_output=True, text=True)


@pytest.mark.smoke
def test_governance_build_dry_run_writes_nothing(tmp_path):
    """--dry-run validates and lists outputs without writing them."""
    # Arrange
    root = _write_governance(tmp_path / "gov")
    out = tmp_path / "web"
    # Act
    _build(root, "--bundle", str(out), "--dry-run")
    # Assert
    assert not out.exists()


@pytest.mark.smoke
def test_governance_build_dry_run_lists_new_output(tmp_path):
    """--dry-run names each output and whether it is new."""
    # Arrange
    root = _write_governance(tmp_path / "gov")
    out = tmp_path / "web"
    # Act
    completed = _build(root, "--bundle", str(out), "--dry-run")
    # Assert
    assert f"{out / 'index.json'} (new)" in completed.stdout


@pytest.mark.smoke
def test_governance_build_refuses_to_replace_without_yes(tmp_path):
    """Replacing an existing output needs --yes."""
    # Arrange
    root = _write_governance(tmp_path / "gov")
    out = tmp_path / "web"
    _build(root, "--bundle", str(out))
    # Act
    completed = _build(root, "--bundle", str(out))
    # Assert
    assert completed.returncode != 0 and "--yes" in completed.stderr


@pytest.mark.smoke
def test_governance_build_replaces_with_yes(tmp_path):
    """--yes replaces an existing output."""
    # Arrange
    root = _write_governance(tmp_path / "gov")
    out = tmp_path / "web"
    _build(root, "--bundle", str(out))
    # Act
    completed = _build(root, "--bundle", str(out), "--yes")
    # Assert
    assert completed.returncode == 0
