#!/usr/bin/env bash
# Manual install for Claude Code (no plugin) and for other agents that run shell commands.
# Usage: git clone https://github.com/DrMatrixx/smartlead-lean && bash smartlead-lean/install.sh
set -e
SRC="$(cd "$(dirname "$0")" && pwd)/skills/smartlead"
DEST="$HOME/.claude/skills/smartlead"
mkdir -p "$DEST" "$HOME/.local/bin"
cp "$SRC/SKILL.md" "$SRC/sl.py" "$DEST/"
chmod +x "$DEST/sl.py"
ln -sf "$DEST/sl.py" "$HOME/.local/bin/sl"
python3 -c "import sys; assert sys.version_info >= (3, 8)" || { echo "Python 3.8 or newer is needed"; exit 1; }
echo "Installed: skill at $DEST, command at ~/.local/bin/sl"
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) echo "Add ~/.local/bin to your PATH, e.g. echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zshrc";; esac
[ -f "$HOME/.config/sl/key" ] || [ -n "$SMARTLEAD_API_KEY" ] || echo "Next: run 'sl key' to save your Smartlead API key (hidden input)."
