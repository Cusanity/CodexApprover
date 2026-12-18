import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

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

    def test_failed_rules_keep_retrying_and_alert_once(self):
        interface = types.ModuleType('Plugin.Interface')
        interface.PluginInterface = type('PluginInterface', (), {
            '__init__': lambda self, manifest: setattr(self, 'meta', manifest),
        })
        logger = types.ModuleType('loguru')
        logger.logger = Mock()
        console = types.ModuleType('codex_console')
        console.read_screen = Mock(return_value=(123, ['choice', 'footer']))
        console.send_keys = Mock()
        console.beep = Mock()
        with patch.dict(sys.modules, {'Plugin': types.ModuleType('Plugin'),
                                     'Plugin.Interface': interface,
                                     'loguru': logger,
                                     'codex_console': console}):
            spec = importlib.util.spec_from_file_location('approver_retry_test', ROOT / 'CodexApprover.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

        rules = [
            {'name': 'first', 'footer': 'footer', 'option': 'choice', 'keys': ['enter']},
            {'name': 'fallback', 'footer': 'footer', 'option': 'choice', 'keys': ['y']},
        ]
        approver = module.CodexApprover(types.SimpleNamespace(
            rules=rules, footer_window=2, option_window=2, max_attempts=2, verify_ms=0))
        approver._dump = Mock(return_value='diagnostic.txt')
        for _ in range(10):
            approver._handle(1)
        self.assertEqual([call.args[1] for call in console.send_keys.call_args_list],
                         [['enter'], ['enter'], ['y'], ['y'], ['enter'],
                          ['enter'], ['y'], ['y'], ['enter'], ['enter']])
        console.beep.assert_called_once()
        approver._dump.assert_called_once()

        console.read_screen.return_value = (123, ['no prompt'])
        self.assertFalse(approver._handle(1))
        console.read_screen.return_value = (123, ['choice', 'footer'])
        approver._handle(1)
        self.assertEqual(console.send_keys.call_args.args[1], ['enter'])

        console.send_keys.reset_mock()
        approver.meta.verify_ms = 1000
        console.read_screen.side_effect = [(123, ['choice', 'footer']),
                                           (123, ['no prompt']),
                                           (123, ['no prompt'])]
        with patch.object(module.time, 'time', side_effect=[0, 0.1]), \
                patch.object(module.time, 'sleep'):
            approver._handle(1)
            self.assertFalse(approver._handle(1))
        console.send_keys.assert_called_once_with(1, ['enter'])


if __name__ == '__main__':
    unittest.main()
