import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import json5


ROOT = Path(__file__).resolve().parent.parent


class CopilotPromptTests(unittest.TestCase):
    def test_screenshot_prompt_matches_affirmative_selection(self):
        interface = types.ModuleType('Plugin.Interface')
        interface.PluginInterface = type('PluginInterface', (), {
            '__init__': lambda self, manifest: setattr(self, 'meta', manifest),
        })
        logger = types.ModuleType('loguru')
        logger.logger = object()
        with patch.dict(sys.modules, {'Plugin': types.ModuleType('Plugin'),
                                     'Plugin.Interface': interface,
                                     'loguru': logger,
                                     'codex_console': types.ModuleType('codex_console')}):
            spec = importlib.util.spec_from_file_location('approver_test', ROOT / 'CodexApprover.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

        manifest = json5.loads((ROOT / 'manifest.json5').read_text(encoding='utf-8'))
        self.assertIn('copilot.exe', manifest['process_names'])
        approver = module.CodexApprover(types.SimpleNamespace(**manifest))
        lines = ['│ Do you want to use this tool? │', '│ ❯ 1. Yes   │',
                 "│   2. Yes, and don't ask again for tool in this repo │",
                 '│   3. No, and tell Copilot what to do differently (Esc to stop) │',
                 '│ ↑/↓ to navigate · enter to select · esc to cancel │']
        self.assertIn(('copilot-yes', ['enter']), approver._match(lines)[1])
        lines[1] = '│   1. Yes │'
        lines[3] = '│ ❯ 3. No, and tell Copilot what to do differently (Esc to stop) │'
        self.assertNotEqual('rule', approver._match(lines)[0])

        lines = ['Allow path access', '↓ 8 more lines below · pgdn/space to view before approving',
                 'Do you want to allow this?', '❯ 1. Yes', '3. No (Esc)',
                 '↑/↓ to navigate · pgup/pgdn to scroll · enter to select · esc to cancel']
        self.assertEqual(('copilot-scroll', ['pgdn']), approver._match(lines)[1][0])


if __name__ == '__main__':
    unittest.main()
