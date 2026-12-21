#!/usr/bin/env python3
"""Select the CI build matrix for the fast or extended two-speed lane."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "scripts" / "ci" / "ci_matrix.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["fast", "extended"], required=True)
    args = parser.parse_args()

    entries = json.loads(CONFIG.read_text(encoding="utf-8"))
    if args.mode == "fast":
        entries = [entry for entry in entries if entry.get("fast")]
    print(json.dumps(entries, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
