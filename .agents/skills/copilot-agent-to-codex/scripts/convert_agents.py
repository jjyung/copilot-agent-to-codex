#!/usr/bin/env python3
"""Convert GitHub Copilot custom agents to Codex custom agent TOML files."""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

KEY_VALUE_RE = re.compile(r"^(?P<key>[A-Za-z0-9_-]+)\s*:\s*(?P<value>.*)$")


@dataclass
class ParsedAgent:
    source: Path
    name: str
    description: str
    body: str


@dataclass
class ResultItem:
    source: Path
    dest: Path | None
    status: str
    message: str


def parse_frontmatter(md_text: str) -> Tuple[Dict[str, str], str]:
    lines = md_text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing or invalid frontmatter block")

    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        raise ValueError("missing or invalid frontmatter block")

    yaml_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :]).strip()

    data: Dict[str, str] = {}
    for raw_line in yaml_lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        kv = KEY_VALUE_RE.match(line)
        if not kv:
            continue
        key = kv.group("key").strip()
        value = kv.group("value").strip()
        if value.startswith(('"', "'")) and value.endswith(('"', "'")) and len(value) >= 2:
            value = value[1:-1]
        data[key] = value

    return data, body


def parse_agent_file(path: Path) -> ParsedAgent:
    text = path.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)

    if not body:
        raise ValueError("empty markdown body")

    name = (fm.get("name") or "").strip()
    if not name:
        name = path.name[:-9] if path.name.endswith(".agent.md") else path.stem

    description = (fm.get("description") or "").strip()
    if not description:
        raise ValueError("missing required frontmatter field: description")

    return ParsedAgent(source=path, name=name, description=description, body=body)


def toml_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def multiline_toml(value: str) -> str:
    safe = value.replace('"""', '\\"\\"\\"')
    return f'"""\n{safe}\n"""'


def render_toml(agent: ParsedAgent) -> str:
    return (
        f'name = "{toml_escape(agent.name)}"\n'
        f'description = "{toml_escape(agent.description)}"\n'
        f'developer_instructions = {multiline_toml(agent.body)}\n'
    )


def next_conflict_path(base_path: Path) -> Path:
    n = 1
    while True:
        cand = Path(f"{base_path}.new{n}")
        if not cand.exists():
            return cand
        n += 1


def convert_one(src: Path, dst_dir: Path, dry_run: bool) -> ResultItem:
    try:
        parsed = parse_agent_file(src)
    except Exception as e:  # noqa: BLE001
        return ResultItem(source=src, dest=None, status="failed", message=str(e))

    dst_base = dst_dir / f"{parsed.name}.toml"
    payload = render_toml(parsed)

    if dst_base.exists():
        dst = next_conflict_path(dst_base)
        status = "conflict_new"
        msg = f"target exists; write candidate {dst.name}"
    else:
        dst = dst_base
        status = "created"
        msg = "new file"

    if not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(payload, encoding="utf-8")

    return ResultItem(source=src, dest=dst, status=status, message=msg)


def run(src_dir: Path, dst_dir: Path, dry_run: bool) -> List[ResultItem]:
    if not src_dir.exists():
        return [ResultItem(source=src_dir, dest=None, status="failed", message="source directory not found")]

    files = sorted(src_dir.glob("*.agent.md"))
    if not files:
        return [ResultItem(source=src_dir, dest=None, status="skipped", message="no .agent.md files found")]

    return [convert_one(src, dst_dir, dry_run=dry_run) for src in files]


def print_report(results: List[ResultItem], dry_run: bool) -> None:
    mode = "DRY-RUN" if dry_run else "APPLY"
    print(f"[convert_agents] mode={mode}")

    groups = {"created": [], "conflict_new": [], "skipped": [], "failed": []}
    for r in results:
        groups.setdefault(r.status, []).append(r)

    for key in ["created", "conflict_new", "skipped", "failed"]:
        items = groups.get(key, [])
        print(f"{key}: {len(items)}")
        for item in items:
            src = str(item.source)
            dst = str(item.dest) if item.dest else "-"
            print(f"  - src={src} dst={dst} msg={item.message}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert GitHub Copilot custom agents to Codex agent TOML files.")
    parser.add_argument("--src", default=".github/agents", help="Source directory containing *.agent.md files")
    parser.add_argument("--dst", default=".codex/agents", help="Destination directory for *.toml files")
    parser.add_argument("--dry-run", action="store_true", help="Parse and plan outputs without writing files")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any failed item exists")
    args = parser.parse_args()

    results = run(src_dir=Path(args.src), dst_dir=Path(args.dst), dry_run=args.dry_run)
    print_report(results, dry_run=args.dry_run)

    if args.strict and any(r.status == "failed" for r in results):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
