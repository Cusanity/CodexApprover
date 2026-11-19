import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parent.parent
INSTALLER = SOURCE / 'deploy_keymousego.py'


class DeployKeymouseGoTests(unittest.TestCase):
    def test_install_and_update_overwrite_existing_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'KeymouseGo'
            root.mkdir()
            (root / 'KeymouseGo.exe').touch()
            command = [sys.executable, str(INSTALLER), str(root)]

            subprocess.run(command, check=True, capture_output=True, text=True)
            plugin = root / 'plugins' / 'CodexApprover'
            manifest = plugin / 'manifest.json5'
            loop = root / 'scripts' / 'codex_approver_loop.json5'
            for name in ('CodexApprover.py', 'codex_console.py', 'manifest.json5'):
                self.assertEqual((plugin / name).read_bytes(), (SOURCE / name).read_bytes())
            self.assertEqual(loop.read_bytes(), (SOURCE / loop.name).read_bytes())

            manifest.write_text('custom manifest', encoding='utf-8')
            loop.write_text('custom loop', encoding='utf-8')
            (plugin / 'CodexApprover.py').write_text('outdated', encoding='utf-8')
            (plugin / 'codex_console.py').write_text('outdated', encoding='utf-8')
            subprocess.run(command, check=True, capture_output=True, text=True)
            for name in ('CodexApprover.py', 'codex_console.py', 'manifest.json5'):
                self.assertEqual((plugin / name).read_bytes(), (SOURCE / name).read_bytes())
            self.assertEqual(loop.read_bytes(), (SOURCE / loop.name).read_bytes())

    def test_rejects_directory_without_keymousego(self):
        with tempfile.TemporaryDirectory() as temp:
            result = subprocess.run([sys.executable, str(INSTALLER), temp],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('No KeymouseGo.exe or KeymouseGo.py', result.stderr)
            self.assertFalse((Path(temp) / 'plugins').exists())


if __name__ == '__main__':
    unittest.main()
