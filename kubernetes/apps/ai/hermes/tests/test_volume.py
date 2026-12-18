"""Run with python3 tests/test_volume.py from the Hermes app directory."""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/prepare-volume.py'


class Layout(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.root.chmod(0o2770)
        self.home = self.root / 'hermes-home'
        self.stage = self.root / '.hermes-migrating'
        self.marker = self.root / '.hermes-migration-v1'
        (self.root / 'lost+found').mkdir()

    def prepare(self, success=True):
        result = subprocess.run([sys.executable, '-IS', str(SCRIPT), str(self.root)], cwd=self.root,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def test_fresh_and_repeat(self):
        self.prepare()
        (self.home / '.private').touch(mode=0o600)
        self.prepare()
        self.assertEqual(self.home.stat().st_mode & 0o7777, 0o700)
        self.assertEqual(self.root.stat().st_mode & 0o7777, 0o2770)
        self.assertEqual((self.home / '.private').stat().st_mode & 0o777, 0o600)

    def legacy(self):
        for name in ('.env', 'config.yaml', 'state.db', 'state.db-wal'):
            (self.root / name).touch()
        (self.root / 'directory with space').mkdir()
        (self.root / 'link').symlink_to('state.db')

    def test_migrate_without_copy(self):
        self.legacy()
        before = {p.name: p.lstat().st_ino for p in self.root.iterdir()
                  if p.name != 'lost+found'}
        self.prepare()
        self.prepare()
        self.assertEqual(before, {p.name: p.lstat().st_ino for p in self.home.iterdir()})
        self.assertTrue((self.root / 'lost+found').is_dir())

    def test_unrelated_stage(self):
        self.legacy()
        self.stage.mkdir()
        (self.stage / 'unrelated').touch()
        mode = self.stage.stat().st_mode
        self.prepare(False)
        self.assertEqual(self.stage.stat().st_mode, mode)
        self.assertTrue((self.stage / 'unrelated').is_file())
        self.assertFalse(self.marker.exists())
        self.assertTrue((self.root / '.env').is_file())

    def test_unrelated_marker(self):
        self.legacy()
        self.marker.write_bytes(b'unrelated')
        self.prepare(False)
        self.assertEqual(self.marker.read_bytes(), b'unrelated')
        self.assertFalse(self.stage.exists())

    def interrupt(self, operation, target):
        self.legacy()
        original = getattr(Path, operation)

        def stop(path, *args, **kwargs):
            if path == target:
                raise InterruptedError
            return original(path, *args, **kwargs)

        with patch.object(sys, 'argv', [str(SCRIPT), str(self.root)]), \
                patch.object(Path, operation, stop), self.assertRaises(InterruptedError):
            runpy.run_path(str(SCRIPT), run_name='__main__')
        self.assertTrue(self.marker.is_file())

    def test_resume_before_mkdir(self):
        self.interrupt('mkdir', self.stage)
        self.prepare()
        self.assertFalse(self.marker.exists())

    def test_resume(self):
        self.interrupt('rename', self.stage)
        (self.stage / '.env').rename(self.root / '.env')
        self.prepare()
        self.assertTrue((self.home / '.env').is_file())

    def test_resume_before_publish(self):
        self.interrupt('rename', self.stage)
        inode = self.stage.stat().st_ino
        self.assertEqual(set(self.root.iterdir()), {self.root / 'lost+found', self.stage, self.marker})
        self.prepare()
        self.assertEqual(self.home.stat().st_ino, inode)
        self.assertTrue((self.home / 'state.db').is_file())
        self.assertFalse(self.marker.exists())

    def test_resume_after_publish(self):
        self.interrupt('unlink', self.marker)
        inode = self.home.stat().st_ino
        self.prepare()
        self.assertEqual(self.home.stat().st_ino, inode)
        self.assertFalse(self.marker.exists())

    def test_collision(self):
        self.interrupt('rename', self.stage)
        (self.root / '.env').write_bytes(b'collision')
        self.prepare(False)
        self.assertEqual((self.root / '.env').read_bytes(), b'collision')
        self.assertEqual((self.stage / '.env').read_bytes(), b'')

    def test_unexpected_staged_data(self):
        self.interrupt('rename', self.stage)
        (self.stage / 'unrelated').touch()
        self.prepare(False)
        self.assertTrue((self.stage / 'unrelated').is_file())
        self.assertFalse(self.home.exists())

    def test_refuse_mixed(self):
        self.legacy()
        self.home.mkdir()
        self.prepare(False)

    def test_refuse_symlink(self):
        self.home.symlink_to(self.root)
        self.prepare(False)

    def test_unknown(self):
        (self.root / 'foreign').touch()
        self.prepare(False)


if __name__ == '__main__':
    unittest.main()
