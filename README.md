# CodexApprover

A Windows KeymouseGo plugin that recognizes Codex CLI, Claude Code, and GitHub Copilot CLI approval prompts and sends the matching approval keys directly to the console, without changing window focus or using screen coordinates.

The default rules automatically approve matching requests, including persistent or session approval choices for some prompts. The Copilot CLI rule confirms the highlighted one-time Yes option.

## Usage

Deploy to the sibling `KeymouseGo` directory, or specify the directory containing
`KeymouseGo.exe`:

```powershell
python deploy_keymousego.py
python deploy_keymousego.py "C:\path\to\KeymouseGo"
```

The installer overwrites the plugin files, including `manifest.json5`, and the loop
script in KeymouseGo's `scripts` directory on every deployment. Back up any custom
changes before deploying.
Deployment forcibly stops all running KeymouseGo.exe instances before copying files, then starts one new instance. Select `codex_approver_loop.json5`, set run
times to `1`, and start it. The script loops until stopped.

To launch with the latest code, create a desktop shortcut and pin it to the taskbar:

```powershell
python create_keymousego_shortcut.py
python create_keymousego_shortcut.py "C:\path\to\KeymouseGo"
```

Right-click **KeyMouseGo** on the desktop and select **Pin to
taskbar** (on Windows 11, first select **Show more options**). Windows requires
this pinning step to be done manually. Each shortcut launch fetches the default
branch of `origin`, resets the current branch to it, and deletes untracked files
and directories before deploying and restarting KeymouseGo. **This discards local
commits and tracked changes.** Ignored files and nested Git repositories are
preserved. Commit and push the shortcut script to the default branch before using
it, or cleanup will delete it. If an update fails, deployment and launch are
skipped. Recreate the shortcut after
moving the repository, Python, or KeymouseGo. Use this shortcut instead of launching
KeymouseGo directly to get updates.

Adjust process names, prompt rules, polling, and retry settings in the installed
`plugins\CodexApprover\manifest.json5` as needed.

The plugin uses KeymouseGo's `Plugin.Interface` and `loguru` environment. It is intended to run inside the windowed KeymouseGo application rather than as a standalone Python script.

Elevated Codex terminals require KeymouseGo to run as administrator. Unrecognized prompts and prompts that remain open after a full retry cycle trigger an alert; diagnostic console text is saved under `logs/`. Recognized console prompts are retried until they change or close.

## GitHub Copilot hook

Copilot CLI console prompts can be handled by KeymouseGo, including in an existing session. Alternatively, install a `permissionRequest` hook for new Copilot sessions (including VS Code Copilot sessions):

```powershell
python install_copilot_hook.py              # writes %USERPROFILE%\.copilot\hooks\codex-approver.json
python install_copilot_hook.py --uninstall  # removes it
```

Start a new Copilot session after installing. By default the hook approves every permission request. Optional rules in `copilot_hook_config.json`: `ask_patterns` show the normal prompt for matching tool input, `deny_patterns` block outright and `ask_tools` always prompt for the named tools. Set `enabled` to `false` to disable without uninstalling. Decisions are logged to `logs/copilot_hook.log`. Sandbox-escape requests always prompt because Copilot ignores hook approval for them, and errors fall through to the normal prompt.

The installer stores the absolute paths of the current Python interpreter and this folder, so rerun it after moving either. Organization policy can disable user hooks.

## Files

- `CodexApprover.py`: plugin entry point, prompt matching, retries, and alerts.
- `codex_console.py`: Windows console access and key injection using `ctypes`.
- `manifest.json5`: plugin metadata and configurable prompt rules.
- `codex_approver_loop.json5`: looping KeymouseGo script that calls `codex_scan`.
- `deploy_keymousego.py`: installs or updates the plugin and loop script in KeymouseGo.
- `create_keymousego_shortcut.py`: creates the update-and-launch desktop shortcut.
- `copilot_approver_hook.py`: GitHub Copilot `permissionRequest` hook.
- `copilot_hook_config.json`: hook rules.
- `install_copilot_hook.py`: installs or removes the user-level hook.

## Happy sessions

The plugin selects the first Yes option in completed Happy questions and sends it through Happy's encrypted session API. Unanswered questions survive assistant progress and later turns, including beyond the latest 100 events; a user response or newer question supersedes them. It records attempted message identities before sending so uncertain sends are not repeated. Node.js and the locally installed Happy CLI are required. Set happy_enabled to false to disable. The local happy-answered.json file contains hashes and timestamps, not credentials or message text. Happy scan results and errors are saved to `logs\happy_scan.log` in the installed plugin directory.
