import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

class HappyLaunchTests(unittest.TestCase):
    def setUp(self):
        interface = types.ModuleType('Plugin.Interface')
        interface.PluginInterface = type('PluginInterface', (), {
            '__init__': lambda self, manifest: setattr(self, 'meta', manifest),
        })
        logger = types.ModuleType('loguru')
        logger.logger = types.SimpleNamespace(warning=Mock(), exception=Mock())
        with patch.dict(sys.modules, {'Plugin': types.ModuleType('Plugin'),
                                      'Plugin.Interface': interface, 'loguru': logger,
                                      'codex_console': types.ModuleType('codex_console')}):
            spec = importlib.util.spec_from_file_location('approver_happy_test', 'CodexApprover.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        self.module = module
        self.approver = module.CodexApprover(types.SimpleNamespace(rules=[]))

    def test_windowed_launch_saves_diagnostics(self):
        module = self.module

        def write_diagnostic(*args, **kwargs):
            self.assertIs(kwargs['stdin'], module.subprocess.DEVNULL)
            self.assertIs(kwargs['stderr'], module.subprocess.STDOUT)
            kwargs['stdout'].write('Happy scan failed: HTTP 503\n')
            return Mock()

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(module, 'LOG_DIR', directory), \
                    patch.object(module.subprocess, 'Popen', side_effect=write_diagnostic):
                self.approver._scan_happy()
            self.assertEqual((Path(directory) / 'happy_scan.log').read_text(encoding='utf-8'),
                             'Happy scan failed: HTTP 503\n')

    def test_failed_scan_warns_once_before_next_poll(self):
        module = self.module
        self.approver._happy_process = Mock(returncode=1)
        self.approver._happy_process.poll.return_value = 1
        self.approver._happy_next_scan = float('inf')
        with patch.object(module.subprocess, 'Popen') as launch:
            self.approver._scan_happy()
            self.approver._scan_happy()
            launch.assert_not_called()
        module.logger.warning.assert_called_once()
        self.assertIn('happy_scan.log', module.logger.warning.call_args.args[0])

    def test_running_scan_is_not_replaced(self):
        self.approver._happy_process = Mock()
        self.approver._happy_process.poll.return_value = None
        with patch.object(self.module.subprocess, 'Popen') as launch:
            self.approver._scan_happy()
            launch.assert_not_called()

if __name__ == '__main__':
    unittest.main()

