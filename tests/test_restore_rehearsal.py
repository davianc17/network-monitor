from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.restore_rehearsal import rehearse


class RestoreRehearsalTests(TestCase):
    def test_restore_preserves_synthetic_evidence_and_rejects_reuse(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "rehearsal"
            result = rehearse(directory)
            self.assertEqual(result["integrity"], "ok")
            self.assertEqual(result["foreign_key_violations"], 0)
            self.assertEqual(result["tables_compared"], 9)
            self.assertEqual(result["rows"]["traffic_attribution"], 1)
            self.assertEqual(result["acknowledged_resolved_alerts"], 1)
            previous = (directory / "restored.db").read_bytes()
            with self.assertRaises(FileExistsError):
                rehearse(directory)
            self.assertEqual((directory / "restored.db").read_bytes(), previous)
