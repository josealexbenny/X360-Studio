#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
work="$HOME/X360-Toolkit-Workspace-v02"
py=python3
if [[ -s "$work/python-path.txt" ]];then py="$(cat "$work/python-path.txt")";fi
"$py" -I -B -u audit.py
if [[ -t 0 ]];then read -r -p "Press Return to finish." done || true;fi
