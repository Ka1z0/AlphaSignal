#!/bin/zsh
cd "$(dirname "$0")" || exit 1
python3 -B bot.py --offline || exit 1
open dashboard.html
exec python3 -B bot.py --watch
