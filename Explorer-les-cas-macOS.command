#!/bin/sh
cd "$(dirname "$0")" || exit 1
iaf_examples_root="$HOME/IAF-exemples-1.2"
if [ ! -f "$iaf_examples_root/gallery.json" ]; then
  python3 tools/seed_cases.py --output "$iaf_examples_root" || exit 1
fi
python3 -m iaf app --root "$iaf_examples_root" --demo --open
