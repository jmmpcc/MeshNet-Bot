"""Regresión de permisos al publicar el mapa desde un recolector Docker.

Uso:
    python3 -m unittest tools.emergencias_guardia.tests.test_public_map_file_permissions

No utiliza Docker, systemd, FTPS ni datos productivos.
"""
from __future__ import annotations

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.emergencias_guardia.emergencias import config


class PublicMapFilePermissionsTests(unittest.TestCase):
    """Verifica la escritura atómica y el aislamiento de archivos internos."""

    def test_repeated_current_writes_remain_group_readable(self) -> None:
        """Cada sustitución atómica conserva el grupo y los permisos 0640."""
        with tempfile.TemporaryDirectory() as root:
            data_dir = Path(root)
            current = data_dir / "current.json"
            with patch.object(config, "DATA_DIR", data_dir):
                for index in range(2):
                    config.atomic_write_json(current, {"updated_at": index})
                    self.assertEqual(
                        stat.S_IMODE(current.stat().st_mode), 0o640
                    )
                    self.assertEqual(current.stat().st_gid, data_dir.stat().st_gid)

    def test_repeated_state_writes_remain_group_readable(self) -> None:
        """El Control Panel puede leer state.json tras cada reemplazo atómico."""
        with tempfile.TemporaryDirectory() as root:
            data_dir = Path(root)
            state = data_dir / "state.json"
            with patch.object(config, "DATA_DIR", data_dir):
                for index in range(2):
                    config.atomic_write_json(state, {"last_success": index})
                    self.assertEqual(stat.S_IMODE(state.stat().st_mode), 0o640)
                    self.assertEqual(state.stat().st_gid, data_dir.stat().st_gid)

    def test_repeated_config_writes_remain_group_readable(self) -> None:
        """La configuración conserva grupo, permisos y contenido tras cada escritura."""
        with tempfile.TemporaryDirectory() as root:
            data_dir = Path(root)
            target = data_dir / "config.json"
            with patch.object(config, "DATA_DIR", data_dir):
                for index in range(2):
                    payload = {"synthetic": index}
                    config.atomic_write_json(target, payload)
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o640)
                    self.assertEqual(target.stat().st_gid, data_dir.stat().st_gid)
                    self.assertEqual(json.loads(target.read_text(encoding="utf-8")), payload)

    def test_explicit_shared_directory_preserves_config_permissions(self) -> None:
        """El panel usa una ruta Docker distinta del DATA_DIR local."""
        with tempfile.TemporaryDirectory() as root:
            local = Path(root) / "local"
            shared = Path(root) / "docker"
            local.mkdir()
            shared.mkdir()
            target = shared / "config.json"
            with patch.object(config, "DATA_DIR", local):
                for revision in range(2):
                    payload = {"revision": revision}
                    config.atomic_write_json(target, payload, shared_data_dir=shared)
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o640)
                    self.assertEqual(target.stat().st_gid, shared.stat().st_gid)
                    self.assertEqual(json.loads(target.read_text(encoding="utf-8")), payload)
                private = shared / "credentials.json"
                config.atomic_write_json(private, {}, shared_data_dir=shared)
                self.assertEqual(stat.S_IMODE(private.stat().st_mode), 0o600)
                outside = Path(root) / "config.json"
                config.atomic_write_json(outside, {}, shared_data_dir=shared)
                self.assertEqual(stat.S_IMODE(outside.stat().st_mode), 0o600)

    def test_other_files_remain_private(self) -> None:
        """Los ficheros internos conservan permisos 0600."""
        with tempfile.TemporaryDirectory() as root:
            data_dir = Path(root)
            with patch.object(config, "DATA_DIR", data_dir):
                for name in ("internal.json", "credentials.json"):
                    target = data_dir / name
                    config.atomic_write_json(target, {"synthetic": True})
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
