import importlib.util
import sys
import types
import unittest
from unittest.mock import patch

class HappyLaunchTests(unittest.TestCase):
    def test_windowed_launch_redirects_all_standard_handles(self):
        interface = types.ModuleType('Plugin.Interface')
        interface.PluginInterface = type('PluginInterface', (), {
            '__init__': lambda self, manifest: setattr(self, 'meta', manifest),
        })
        logger = types.ModuleType('loguru')
        logger.logger = types.SimpleNamespace(warning=lambda *a: None, exception=lambda *a: None)
        with patch.dict(sys.modules, {'Plugin': types.ModuleType('Plugin'),
                                      'Plugin.Interface': interface, 'loguru': logger,
                                      'codex_console': types.ModuleType('codex_console')}):
            spec = importlib.util.spec_from_file_location('approver_happy_test', 'CodexApprover.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        approver = module.CodexApprover(types.SimpleNamespace(rules=[]))
        with patch.object(module.subprocess, 'Popen') as launch:
            approver._scan_happy()
            self.assertIs(launch.call_args.kwargs['stdin'], module.subprocess.DEVNULL)
            self.assertIs(launch.call_args.kwargs['stdout'], module.subprocess.DEVNULL)
            self.assertIs(launch.call_args.kwargs['stderr'], module.subprocess.DEVNULL)

if __name__ == '__main__':
    unittest.main()

