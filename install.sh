#!/bin/bash
# Usage Pulse: link the widget into Übersicht, then take a first sample.
cd "$(dirname "$0")" || exit 1

WIDGETS="$HOME/Library/Application Support/Übersicht/widgets"
if ! ls /Applications | grep -qi "bersicht"; then
  echo "Übersicht is not installed. Get it with:  brew install --cask ubersicht"
  exit 1
fi
mkdir -p "$WIDGETS"
ln -sfn "$PWD/ubersicht/usage-pulse.widget" "$WIDGETS/usage-pulse.widget"
echo "Linked widget into: $WIDGETS"

# zsh: save a time with every command, so "today" and "7 days" work for commands
if [ -f "$HOME/.zshrc" ] && ! grep -q "EXTENDED_HISTORY" "$HOME/.zshrc"; then
  echo "Tip: add this line to ~/.zshrc so commands get timestamps:"
  echo "  setopt EXTENDED_HISTORY INC_APPEND_HISTORY"
fi

/usr/bin/python3 backend/usage.py tick --print
echo
echo "It counts one minute at a time, so the numbers grow through the day."
echo "If the card does not show: Übersicht menu bar icon > Refresh All Widgets"
