"""Git-native PR review entry point. Exit 1 when any review is blocked."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from iaf.git_review import run_repository
from iaf.model import FrameworkError


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT, help="Repository containing reviews/*/manifest.json")
    p.add_argument("--output", type=Path, required=True, help="New directory for PR evidence")
    p.add_argument("--manifest", type=Path, action="append", help="Select one or more review manifests")
    args = p.parse_args(argv)
    try:
        result = run_repository(args.root, args.output, args.manifest)
    except (FrameworkError, OSError, ValueError) as exc:
        print("IAF review runner error:", exc, file=sys.stderr)
        return 1
    print("IAF Git reviews:", result["total"], "; blocked:", result["blocked"], "; human review required:", result["ready_for_human_review"])
    print("Evidence:", args.output / "REPORT.md")
    return 1 if result["blocked"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
