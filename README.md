<img src="assets/icon.png" width="96" alt="Usage Pulse icon">

# Usage Pulse widget

A **macOS desktop widget** that shows **where your Mac time goes**: each app as a **% of the time the Mac was awake**,
and your **terminal habits** (git, gh, python3 …) with your top **git subcommands**. **Today ⇄ 7 days** switch.
GitHub dark theme, 4th card next to Repo Radar, Contest Clock and Phase Board. **No Claude, no special permissions, nothing leaves the Mac.**

## How it works (the attendance-register picture)

- Every **minute** the widget runs `backend/usage.py tick` → it writes **one line** in today's register:
  `15:42 <tab> Ghostty` (or `(idle)` if no key/mouse for **2 min**)
- **App %** = minutes of that app ÷ minutes the Mac was awake (= lines in the register)
- **Commands** are counted from **`~/.zsh_history`** (`git add . && git commit` counts as 2: add + commit)

Why one line per minute? → it is just a count → **no screen recording, no keylogging**, just the front app's name.

| Asks macOS | Tool | Permission |
|---|---|---|
| front app | `lsappinfo front` | none |
| idle time | `ioreg -c IOHIDSystem` (HIDIdleTime) | none |
| commands | reads `~/.zsh_history` | none |

**Acronym: F-I-H** → **F**ront app, **I**dle time, **H**istory.

## Install (one time)

```bash
cd ~/Shrinkhal-Github/usage-pulse-widget
bash install.sh
```

For "today" / "7 days" to work on **commands**, zsh must save times (once):
```bash
echo 'setopt EXTENDED_HISTORY INC_APPEND_HISTORY' >> ~/.zshrc && source ~/.zshrc
```
Without it the Terminal section shows your **all-time** history and says so.

## Use it

- **Today / 7 days** switch under the header
- **Drag the header** to move · **double-click the header** → default spot
- **Resize it: drag the grip ⌟ in the bottom-right corner**
- **Scroll the list** with the trackpad / mouse wheel
- Data: `~/.usage-pulse/samples/<date>.tsv` (one line per minute) · `report.json` · `error.log`
- It only counts minutes while Übersicht runs (it starts at login) → the first day starts from install time

## Run the backend alone

```bash
cd ~/Shrinkhal-Github/usage-pulse-widget/backend
python3 usage.py report --print          # today + 7 days in the terminal
python3 -m unittest -v test_usage.py     # tests (12), no macOS needed
```

## Credits

- **Shrinkhal** ([@Shrinkhal01](https://github.com/Shrinkhal01)): idea, testing on a real Mac, every git command
- **Claude** (Anthropic): pair programmer; wrote the backend, tests and widget with Shrinkhal
