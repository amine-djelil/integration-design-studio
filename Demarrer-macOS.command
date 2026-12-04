#!/bin/sh
cd "$(dirname "$0")" || exit 1
python3 -m iaf app --root "$HOME/IAF-projects" --open
