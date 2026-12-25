# Usage Pulse

[![Tests](https://github.com/Shrinkhal01/usage-pulse-widget/actions/workflows/tests.yml/badge.svg)](https://github.com/Shrinkhal01/usage-pulse-widget/actions/workflows/tests.yml)

A **macOS desktop widget** that shows **where your Mac time goes**:

- every app as a **% of the time your Mac was awake** (Terminal 36%, Chrome 25%, VS Code 16% …)
- your **terminal habits**: which commands you run most (`git`, `gh`, `python3` …) and your top **git** subcommands
- a **Today ⇄ 7 days** switch

It runs on [Übersicht](https://tracesof.net/uebersicht/) with a small Python script.
**No accounts, no special permissions, nothing leaves your Mac.**

---

## Requirements

| Need | Check | Get it |
|---|---|---|
| macOS 12 or newer | — | — |
| Übersicht (free) | `ls /Applications \| grep -i bersicht` | `brew install --cask ubersicht` or [download](https://tracesof.net/uebersicht/) |
| Python 3 (comes with Xcode Command Line Tools) | `/usr/bin/python3 --version` | `xcode-select --install` |
| zsh (the default macOS shell) | `echo $SHELL` | — |

No Python packages: it uses only the standard library.

## Install (2 minutes)

```bash
# 1. Get the code (any folder is fine)
git clone https://github.com/Shrinkhal01/usage-pulse-widget.git
cd usage-pulse-widget

# 2. Open Übersicht once so its widgets folder exists
open -a "Übersicht"   # if that fails: open /Applications/*bersicht.app

# 3. Link the widget into Übersicht and take a first sample
bash install.sh

# 4. Let zsh save a time with every command (so "Today" works for commands)
echo 'setopt EXTENDED_HISTORY INC_APPEND_HISTORY' >> ~/.zshrc && source ~/.zshrc
```

The card appears on your desktop. If not: **Übersicht menu bar icon → Refresh All Widgets**.

- `install.sh` makes a **symlink** from Übersicht's widgets folder to this repo → **because** of that, `git pull` updates the widget, and the widget finds its Python script wherever you cloned it.
- Step 4 is optional. Without it, the Terminal section shows your **all-time** history and says so.

## Use it

| Action | How |
|---|---|
| Switch period | click **Today** / **7 days** |
| Move | drag the **header** (big number + title) |
| Resize | drag the **⌟ grip** in the bottom-right corner (taller = more rows) |
| Scroll | trackpad / mouse wheel over the list |
| Reset position + size | **double-click** the header |

The numbers start at **install time** and grow **one minute at a time**, so give it a day.

## How it works (the attendance-register picture)

Every minute the widget runs `backend/usage.py tick`, which writes **one line** into today's register:

```
~/.usage-pulse/samples/2026-12-20.tsv
15:41   Ghostty
15:42   Google Chrome
15:43   (idle)          <- no key or mouse for 2+ minutes
```

- **App %** = that app's lines ÷ all lines (all lines = minutes the Mac was awake)
- **Commands** are counted from `~/.zsh_history`; `git add . && git commit` counts as **2** (add, commit)

| What it asks macOS | Tool | Permission |
|---|---|---|
| front app | `lsappinfo front`, or AppKit via `osascript` if that fails | none |
| idle time | `ioreg -c IOHIDSystem` (HIDIdleTime) | none |
| your commands | reads `~/.zsh_history` | none |

**Acronym: F-I-H** → **F**ront app, **I**dle time, **H**istory.

## Privacy

- It records **only the app name** per minute: **no screenshots, no window titles, no keystrokes, no URLs**.
- Command stats keep only the **command name** (`git`, `python3`) and the **git subcommand** (`push`), never arguments, paths or messages.
- Everything stays in `~/.usage-pulse/` on your Mac. Delete that folder any time to reset.

## Change it

| Want | Where |
|---|---|
| Idle after N minutes (default 2) | `IDLE_LIMIT_SEC` in `backend/usage.py` |
| More apps / commands listed | `TOP_APPS`, `TOP_COMMANDS` in `backend/usage.py` |
| A different history file (e.g. bash) | `python3 backend/usage.py tick --history ~/.bash_history` |
| Default position / size | `top`, `left`, `width`, `height` in `className` of `ubersicht/usage-pulse.widget/index.jsx` |

## Troubleshooting

| You see | Do this |
|---|---|
| "Taking the first sample…" for more than a minute | read `~/.usage-pulse/error.log`; run `python3 backend/usage.py tick --print` in the repo |
| "… where the front app was not detected" | read `~/.usage-pulse/debug.log`: it shows what macOS answered to both checks (lsappinfo, then AppKit) |
| Terminal section says "all-time" | do install step 4, then open a new terminal |
| Card not on the desktop | Übersicht menu → **Refresh All Widgets**; check `ls ~/Library/Application\ Support/Übersicht/widgets/` |

## Uninstall

```bash
rm ~/Library/Application\ Support/Übersicht/widgets/usage-pulse.widget   # the symlink only
rm -r ~/.usage-pulse                                                      # your usage data
```

## For developers

```bash
python3 backend/usage.py report --print       # today + 7 days in the terminal
cd backend && python3 -m unittest -v test_usage.py   # 16 tests, no macOS needed
```

```
backend/usage.py                      sampler + report (one file, standard library only)
backend/test_usage.py                 tests with fake samples and history
ubersicht/usage-pulse.widget/index.jsx   the card (React/JSX, rendered by Übersicht)
install.sh                            links the widget into Übersicht
```

## Related widgets

Same look, same controls: [**Repo Radar**](https://github.com/Shrinkhal01/repo-radar-widget) (git status of all your repos) and [**Contest Clock**](https://github.com/Shrinkhal01/contest-clock-widget) (Codeforces / LeetCode / CodeChef / AtCoder countdowns).

## Credits

- **Shrinkhal** ([@Shrinkhal01](https://github.com/Shrinkhal01)): idea, testing on a real Mac
- **Claude** (Anthropic): pair programmer; wrote the backend, tests and widget with Shrinkhal

## Licence

MIT. See [LICENSE](LICENSE).
