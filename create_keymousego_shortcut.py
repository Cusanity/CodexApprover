"""Create a Windows shortcut that updates and launches KeyMouseGo."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from deploy_keymousego import DEFAULT_KEYMOUSEGO, SOURCE


def launch(keymousego: Path) -> None:
    remote = subprocess.run(
        ['git', 'ls-remote', '--symref', 'origin', 'HEAD'],
        cwd=SOURCE, check=True, capture_output=True, text=True,
    )
    default_branch = next(
        (line[5:].split('\t', 1)[0] for line in remote.stdout.splitlines()
         if line.startswith('ref: refs/heads/') and line.endswith('\tHEAD')),
        None,
    )
    if default_branch is None:
        raise ValueError('Could not determine the default branch of origin')
    subprocess.run(['git', 'fetch', '--no-tags', 'origin', default_branch], cwd=SOURCE, check=True)
    subprocess.run(['git', 'reset', '--hard', 'FETCH_HEAD'], cwd=SOURCE, check=True)
    subprocess.run(['git', 'clean', '-fd'], cwd=SOURCE, check=True)
    subprocess.run(
        [sys.executable, str(SOURCE / 'deploy_keymousego.py'), str(keymousego)],
        cwd=SOURCE, check=True,
    )


def create_shortcut(keymousego: Path) -> None:
    executable = keymousego / 'KeymouseGo.exe'
    if not executable.is_file():
        raise ValueError(f'KeymouseGo.exe not found in {keymousego}')

    env = os.environ.copy()
    env['CODEX_APPROVER_PYTHON'] = sys.executable
    env['CODEX_APPROVER_ARGS'] = subprocess.list2cmdline(
        [str(Path(__file__).resolve()), '--launch', str(keymousego)]
    )
    env['CODEX_APPROVER_SOURCE'] = str(SOURCE)
    env['CODEX_APPROVER_ICON'] = str(executable)
    subprocess.run([
        'powershell.exe', '-NoProfile', '-NonInteractive', '-Command',
        """
$ErrorActionPreference = 'Stop'
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$path = Join-Path $desktop 'KeyMouseGo (update and launch).lnk'
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($path)
$shortcut.TargetPath = $env:CODEX_APPROVER_PYTHON
$shortcut.Arguments = $env:CODEX_APPROVER_ARGS
$shortcut.WorkingDirectory = $env:CODEX_APPROVER_SOURCE
$shortcut.IconLocation = $env:CODEX_APPROVER_ICON
$shortcut.Description = 'Update CodexApprover and launch KeyMouseGo'
$shortcut.Save()
Write-Output "Created $path"
""",
    ], check=True, env=env)
    print('Right-click the desktop shortcut and pin it to the taskbar.')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('keymousego_dir', nargs='?', type=Path, default=DEFAULT_KEYMOUSEGO,
                        help='Directory containing KeyMouseGo.exe (default: sibling KeymouseGo directory)')
    parser.add_argument('--launch', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if os.name != 'nt':
            raise OSError('This shortcut requires Windows')
        keymousego = args.keymousego_dir.resolve()
        if args.launch:
            launch(keymousego)
        else:
            create_shortcut(keymousego)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'KeyMouseGo update and launch failed: {error}', file=sys.stderr)
        if args.launch and sys.stdin.isatty():
            input('Press Enter to close...')
        raise SystemExit(1)


if __name__ == '__main__':
    main()
