from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import database
from scripts.offline_smoke import isolated_path


class SmokeDatabaseTests(TestCase):
    def test_refuses_production_and_existing_paths(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            production = root / "data" / "network_monitor.db"
            with patch.object(database, "DEFAULT_DB_PATH", production):
                with self.assertRaises(ValueError):
                    isolated_path(production)
                self.assertFalse(production.exists())
                existing = root / "existing.db"
                existing.write_bytes(b"existing")
                with self.assertRaises(FileExistsError):
                    isolated_path(existing)
                self.assertEqual(existing.read_bytes(), b"existing")
