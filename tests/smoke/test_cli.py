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


@pytest.mark.smoke
def test_governance_export_uses_scitex_user_directory(tmp_path):
    """The CLI loads publications from the configured SciTeX user root."""
    # Arrange
    root = tmp_path / "scitex"
    governance = root / "affairs" / "governance"
    public = governance / "public"
    public.mkdir(parents=True)
    (governance / "publications.yaml").write_text(
        "schema_version: 1\n"
        "publications:\n"
        "  - slug: quality\n"
        "    language: en\n"
        "    title: Quality policy\n"
        "    approved_on: 2026-01-15\n",
        encoding="utf-8",
    )
    (public / "quality.en.md").write_text("# Quality policy\n", encoding="utf-8")
    env = dict(os.environ, SCITEX_DIR=str(root))
    env.pop("SCITEX_AFFAIRS_GOVERNANCE_MANIFEST", None)
    command = [sys.executable, "-m", "scitex_affairs", "governance", "export"]

    # Act
    completed = subprocess.run(
        command, cwd=tmp_path, env=env, check=True, capture_output=True, text=True
    )

    # Assert
    assert json.loads(completed.stdout) == [
        {
            "slug": "quality",
            "language": "en",
            "title": "Quality policy",
            "approved_on": "2026-01-15",
            "markdown": "# Quality policy\n",
        }
    ]
