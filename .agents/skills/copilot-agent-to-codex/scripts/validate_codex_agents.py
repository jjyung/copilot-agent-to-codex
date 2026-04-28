#!/usr/bin/env python3
"""Validate Codex custom agent TOML files.

Checks:
- TOML parseable
- required keys exist: name, description, developer_instructions
- required values are non-empty strings
"""

from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

REQUIRED_KEYS = ("name", "description", "developer_instructions")


def validate_file(path: Path) -> tuple[bool, list[str]]:
    errors: list[str] = []
    try:
        with path.open("rb") as f:
            data = tomllib.load(f)
    except Exception as e:  # noqa: BLE001
        return False, [f"TOML parse error: {e}"]

    for key in REQUIRED_KEYS:
        if key not in data:
            errors.append(f"missing required key: {key}")
            continue
        val = data[key]
        if not isinstance(val, str):
            errors.append(f"key '{key}' must be string, got {type(val).__name__}")
            continue
        if not val.strip():
            errors.append(f"key '{key}' must be non-empty")

    return len(errors) == 0, errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate .codex/agents/*.toml")
    parser.add_argument("--dir", default=".codex/agents", help="Directory containing agent TOML files")
    parser.add_argument("--glob", default="*.toml", help="Glob pattern to match files")
    parser.add_argument("--fail-on-empty", action="store_true", help="Return non-zero when no files matched")
    args = parser.parse_args()

    root = Path(args.dir)
    if not root.exists() or not root.is_dir():
        print(f"[FAIL] directory not found: {root}")
        return 2

    paths = sorted(root.glob(args.glob))
    if not paths:
        print(f"[WARN] no files matched: {root}/{args.glob}")
        return 2 if args.fail_on_empty else 0

    all_ok = True
    for p in paths:
        ok, errs = validate_file(p)
        if ok:
            print(f"[OK]   {p}")
        else:
            all_ok = False
            print(f"[FAIL] {p}")
            for e in errs:
                print(f"  - {e}")

    return 0 if all_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
