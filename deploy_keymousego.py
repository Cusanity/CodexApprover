"""Install or update CodexApprover and restart the packaged KeymouseGo app."""

import argparse
import csv
import shutil
import subprocess
from pathlib import Path


SOURCE = Path(__file__).resolve().parent
DEFAULT_KEYMOUSEGO = SOURCE.parent / 'KeymouseGo'
PLUGIN_FILES = ('CodexApprover.py', 'codex_console.py', 'manifest.json5', 'happy_approver.cjs')


def stop_keymousego() -> None:
    """Stop all packaged KeymouseGo instances, failing if Windows cannot stop them."""
    result = subprocess.run(
        ['tasklist', '/FI', 'IMAGENAME eq KeymouseGo.exe', '/FO', 'CSV', '/NH'],
        check=True, capture_output=True, text=True,
    )
    running = any(row and row[0].lower() == 'keymousego.exe'
                  for row in csv.reader(result.stdout.splitlines()))
    if running:
        subprocess.run(['taskkill', '/F', '/IM', 'KeymouseGo.exe'],
                       check=True, capture_output=True, text=True)
        print('Stopped running KeymouseGo instances.')


def deploy(keymousego: Path) -> None:
    keymousego = keymousego.resolve()
    executable = keymousego / 'KeymouseGo.exe'
    if not executable.is_file():
        raise ValueError(f'Automatic restart requires KeymouseGo.exe in {keymousego}')

    plugin_dir = keymousego / 'plugins' / 'CodexApprover'
    script_dir = keymousego / 'scripts'
    if plugin_dir.resolve() == SOURCE:
        raise ValueError('The plugin destination is the source directory')

    stop_keymousego()
    plugin_dir.mkdir(parents=True, exist_ok=True)
    script_dir.mkdir(parents=True, exist_ok=True)
    for name in PLUGIN_FILES:
        shutil.copy2(SOURCE / name, plugin_dir / name)
        print(f'Updated {plugin_dir / name}')

    target = script_dir / 'codex_approver_loop.json5'
    shutil.copy2(SOURCE / target.name, target)
    print(f'Updated {target}')

    subprocess.Popen([str(executable)], cwd=str(keymousego))
    print('Restarted KeymouseGo. Select codex_approver_loop.json5, set run times to 1, and start it.')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('keymousego_dir', nargs='?', type=Path, default=DEFAULT_KEYMOUSEGO,
                        help='Directory containing KeymouseGo.exe (default: sibling KeymouseGo directory)')
    args = parser.parse_args()
    try:
        deploy(args.keymousego_dir)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Deployment failed: {error}\n')


if __name__ == '__main__':
    main()