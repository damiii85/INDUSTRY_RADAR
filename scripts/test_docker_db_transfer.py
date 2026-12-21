"""Offline checks for DB preservation and binary backup handling."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import docker_db_transfer as transfer


class TransferTests(unittest.TestCase):
    def test_backup_never_overwrites_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "existing.dump"
            target.write_bytes(b"keep")
            with patch.object(transfer, "docker") as docker:
                with self.assertRaises(FileExistsError):
                    transfer.backup("db", target)
                docker.assert_not_called()
            self.assertEqual(target.read_bytes(), b"keep")

    def test_failed_backup_removes_partial_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "failed.dump"
            with patch.object(transfer, "docker", side_effect=OSError("offline")):
                with self.assertRaises(OSError):
                    transfer.backup("db", target)
            self.assertFalse(target.exists())

    def test_existing_database_stops_before_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.dump"
            source.write_bytes(b"archive")
            with patch.object(transfer, "docker", side_effect=[
                None, subprocess.CalledProcessError(1, "createdb"),
            ]) as docker:
                with self.assertRaises(subprocess.CalledProcessError):
                    transfer.restore("db", source, "radar_import_home")
                self.assertEqual(docker.call_count, 2)

    def test_restore_rejects_original_database_name(self):
        with patch.object(transfer, "docker") as docker:
            with self.assertRaises(ValueError):
                transfer.restore("db", Path("unused"), "industry_radar")
            docker.assert_not_called()


if __name__ == "__main__":
    unittest.main()
