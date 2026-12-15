import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import create_keymousego_shortcut as shortcut


class ShortcutTests(unittest.TestCase):
    def test_launch_resets_and_cleans_real_checkout(self):
        run = subprocess.run
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'source'
            source.mkdir()

            def git(*args, cwd=source):
                run(['git', *args], cwd=cwd, check=True, capture_output=True, text=True)

            git('init', '-q')
            git('symbolic-ref', 'HEAD', 'refs/heads/main')
            git('config', 'user.name', 'Test')
            git('config', 'user.email', 'test@example.com')
            (source / '.gitignore').write_text('ignored.txt\n')
            (source / 'tracked.txt').write_text('remote')
            git('add', '.')
            git('commit', '-qm', 'Initial commit')
            origin = root / 'origin.git'
            git('clone', '--bare', str(source), str(origin), cwd=root)
            checkout = root / 'checkout'
            git('clone', str(origin), str(checkout), cwd=root)
            (checkout / 'tracked.txt').write_text('local')
            (checkout / 'untracked.txt').write_text('local')
            (checkout / 'ignored.txt').write_text('keep')

            def run_git_or_deploy(command, **kwargs):
                if command[0] == 'git':
                    return run(command, **kwargs)
                return subprocess.CompletedProcess(command, 0)

            with patch.object(shortcut, 'SOURCE', checkout), \
                    patch('create_keymousego_shortcut.subprocess.run', side_effect=run_git_or_deploy):
                shortcut.launch(root / 'KeyMouseGo')
            self.assertEqual((checkout / 'tracked.txt').read_text(), 'remote')
            self.assertFalse((checkout / 'untracked.txt').exists())
            self.assertEqual((checkout / 'ignored.txt').read_text(), 'keep')

    @patch('create_keymousego_shortcut.subprocess.run')
    def test_launch_matches_remote_default_before_deploying(self, run):
        run.return_value.stdout = 'ref: refs/heads/main\tHEAD\nabc123\tHEAD\n'
        root = Path('KeyMouseGo')
        shortcut.launch(root)
        self.assertEqual(run.call_args_list[0].args[0], ['git', 'ls-remote', '--symref', 'origin', 'HEAD'])
        self.assertEqual(run.call_args_list[1].args[0], ['git', 'fetch', '--no-tags', 'origin', 'refs/heads/main'])
        self.assertEqual(run.call_args_list[2].args[0], ['git', 'reset', '--hard', 'FETCH_HEAD'])
        self.assertEqual(run.call_args_list[3].args[0], ['git', 'clean', '-fd'])
        self.assertEqual(
            run.call_args_list[4].args[0],
            [sys.executable, str(shortcut.SOURCE / 'deploy_keymousego.py'), str(root)],
        )
        for call in run.call_args_list:
            self.assertEqual(call.kwargs['cwd'], shortcut.SOURCE)
            self.assertTrue(call.kwargs['check'])

    @patch('create_keymousego_shortcut.subprocess.run')
    def test_failed_fetch_does_not_reset_or_deploy(self, run):
        remote = subprocess.CompletedProcess([], 0, 'ref: refs/heads/main\tHEAD\n')
        run.side_effect = [remote, subprocess.CalledProcessError(1, 'git fetch')]
        with self.assertRaises(subprocess.CalledProcessError):
            shortcut.launch(Path('KeyMouseGo'))
        self.assertEqual(run.call_count, 2)

    @patch('create_keymousego_shortcut.subprocess.run')
    def test_missing_remote_head_does_not_reset_or_deploy(self, run):
        run.return_value.stdout = 'abc123\tHEAD\n'
        with self.assertRaisesRegex(ValueError, 'Could not determine the default branch'):
            shortcut.launch(Path('KeyMouseGo'))
        run.assert_called_once()

    @patch('create_keymousego_shortcut.subprocess.run')
    def test_shortcut_passes_quoted_paths_to_powershell(self, run):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'Key Mouse Go'
            root.mkdir()
            (root / 'KeymouseGo.exe').touch()
            shortcut.create_shortcut(root)
            env = run.call_args.kwargs['env']
            self.assertEqual(env['CODEX_APPROVER_PYTHON'], sys.executable)
            self.assertEqual(
                env['CODEX_APPROVER_ARGS'],
                subprocess.list2cmdline([str(Path(shortcut.__file__).resolve()), '--launch', str(root)]),
            )
            self.assertEqual(env['CODEX_APPROVER_ICON'], str(root / 'KeymouseGo.exe'))
            self.assertTrue(run.call_args.kwargs['check'])

    @patch('create_keymousego_shortcut.subprocess.run')
    def test_missing_executable_does_not_create_shortcut(self, run):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, 'KeymouseGo.exe not found'):
                shortcut.create_shortcut(Path(temp))
        run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
