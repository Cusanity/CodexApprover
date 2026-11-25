import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import deploy_keymousego as installer


SOURCE = Path(__file__).resolve().parent.parent


class DeployKeymouseGoTests(unittest.TestCase):
    @patch('deploy_keymousego.subprocess.Popen')
    @patch('deploy_keymousego.subprocess.run')
    def test_stops_instances_before_copy_and_restarts(self, run, popen):
        run.return_value = subprocess.CompletedProcess([], 0, '"KeymouseGo.exe","123","Console","1","10 K"\n', '')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'KeymouseGo'
            root.mkdir()
            (root / 'KeymouseGo.exe').touch()
            installer.deploy(root)
            self.assertEqual(run.call_args_list[1].args[0], ['taskkill', '/F', '/IM', 'KeymouseGo.exe'])
            plugin = root / 'plugins' / 'CodexApprover'
            for name in installer.PLUGIN_FILES:
                self.assertEqual((plugin / name).read_bytes(), (SOURCE / name).read_bytes())
            self.assertEqual((root / 'scripts' / 'codex_approver_loop.json5').read_bytes(),
                             (SOURCE / 'codex_approver_loop.json5').read_bytes())
            popen.assert_called_once_with([str(root / 'KeymouseGo.exe')], cwd=str(root))

    @patch('deploy_keymousego.subprocess.Popen')
    @patch('deploy_keymousego.subprocess.run')
    def test_no_running_instance_does_not_fail(self, run, popen):
        run.return_value = subprocess.CompletedProcess([], 0, 'INFO: No tasks are running\n', '')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'KeymouseGo.exe').touch()
            installer.deploy(root)
            self.assertEqual(run.call_count, 1)
            popen.assert_called_once()

    @patch('deploy_keymousego.subprocess.Popen')
    @patch('deploy_keymousego.subprocess.run')
    def test_stop_failure_does_not_copy_or_restart(self, run, popen):
        run.side_effect = [subprocess.CompletedProcess([], 0, '"KeymouseGo.exe","123"\n', ''),
                           subprocess.CalledProcessError(1, 'taskkill')]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'KeymouseGo.exe').touch()
            with self.assertRaises(subprocess.CalledProcessError):
                installer.deploy(root)
            self.assertFalse((root / 'plugins').exists())
            popen.assert_not_called()

    @patch('deploy_keymousego.subprocess.run')
    def test_rejects_directory_without_packaged_executable(self, run):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'KeymouseGo.py').touch()
            with self.assertRaisesRegex(ValueError, 'requires KeymouseGo.exe'):
                installer.deploy(root)
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()