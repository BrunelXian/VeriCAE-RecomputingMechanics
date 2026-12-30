"""Scope controls for public project skills. These tests never run the probes."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import check_registry as registry


class RegistryScope(unittest.TestCase):
    def test_unregistered_skill_assets_are_in_scope(self):
        expected = {".agents/skills/unlisted.py", ".agents/skills/example/scripts/other.py",
                    ".agents/skills/example/scripts/run", ".agents/skills/example/agents/config.yaml",
                    ".agents/skills/example/__pycache__/rogue.py", "docs/evolution/experience.json"}
        ignored = {".agents/skills/example/__pycache__/sample.cpython-312.pyc", "runs/task/scratch.py"}
        with TemporaryDirectory() as folder, patch.object(registry, "ROOT", Path(folder)):
            for name in expected | ignored:
                p = registry.ROOT / name
                p.parent.mkdir(exist_ok=True, parents=True)
                p.write_bytes(b"# Inert registry probe\n")
            found = {p.relative_to(registry.ROOT).as_posix()
                     for p in registry.files() if registry.needs_record(p)}
            self.assertEqual(found, expected)
