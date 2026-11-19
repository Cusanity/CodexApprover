"""Install or update CodexApprover in a KeymouseGo installation."""

import argparse
import shutil
from pathlib import Path


SOURCE = Path(__file__).resolve().parent
DEFAULT_KEYMOUSEGO = SOURCE.parent / 'KeymouseGo'
PLUGIN_FILES = ('CodexApprover.py', 'codex_console.py', 'manifest.json5')


def deploy(keymousego: Path) -> None:
    keymousego = keymousego.resolve()
    if not any((keymousego / name).is_file() for name in ('KeymouseGo.exe', 'KeymouseGo.py')):
        raise ValueError(f'No KeymouseGo.exe or KeymouseGo.py found in {keymousego}')

    plugin_dir = keymousego / 'plugins' / 'CodexApprover'
    script_dir = keymousego / 'scripts'
    if plugin_dir.resolve() == SOURCE:
        raise ValueError('The plugin destination is the source directory')

    plugin_dir.mkdir(parents=True, exist_ok=True)
    script_dir.mkdir(parents=True, exist_ok=True)
    for name in PLUGIN_FILES:
        shutil.copy2(SOURCE / name, plugin_dir / name)
        print(f'Updated {plugin_dir / name}')

    target = script_dir / 'codex_approver_loop.json5'
    shutil.copy2(SOURCE / target.name, target)
    print(f'Updated {target}')

    print('Restart KeymouseGo, select codex_approver_loop.json5, and set run times to 1.')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('keymousego_dir', nargs='?', type=Path, default=DEFAULT_KEYMOUSEGO,
                        help='Directory containing KeymouseGo.exe or KeymouseGo.py '
                             '(default: sibling KeymouseGo directory)')
    args = parser.parse_args()
    try:
        deploy(args.keymousego_dir)
    except (OSError, ValueError) as error:
        parser.exit(1, f'Deployment failed: {error}\n')


if __name__ == '__main__':
    main()
