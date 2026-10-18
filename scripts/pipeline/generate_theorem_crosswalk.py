#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


THEOREM_RE = re.compile(r"^\s*theorem\s+([^\s(]+)", flags=re.M)


def parse_code_section(lines: list[str], start_label: str) -> list[str]:
    capture = False
    collected: list[str] = []
    for line in lines:
        if line.startswith(start_label):
            capture = True
            remainder = line.split(":", 1)[1].strip()
            if remainder:
                collected.extend(re.findall(r"`([^`]+)`", remainder) or [remainder])
            continue
        if capture and re.match(r"^[A-Z][A-Za-z\- ]+:", line):
            break
        if capture:
            stripped = line.strip()
            if stripped.startswith("- "):
                value = stripped[2:].strip()
                collected.extend(re.findall(r"`([^`]+)`", value) or [value])
            elif stripped:
                collected.extend(re.findall(r"`([^`]+)`", stripped) or [stripped])
    return collected


def parse_text_section(lines: list[str], start_label: str) -> str:
    capture = False
    collected: list[str] = []
    for line in lines:
        if line.startswith(start_label):
            capture = True
            remainder = line.split(":", 1)[1].strip()
            if remainder:
                collected.append(remainder)
            continue
        if capture and re.match(r"^[A-Z][A-Za-z\- ]+:", line):
            break
        if capture:
            stripped = line.strip()
            if stripped.startswith("- "):
                collected.append(stripped[2:].strip())
            elif stripped:
                collected.append(stripped)
    return " ".join(collected).strip()


def parse_card(path: Path) -> dict[str, object]:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0].lstrip("# ").strip()
    theorem_names = parse_code_section(lines, "Lean theorem names") or parse_code_section(lines, "Lean theorem name")
    file_path = parse_code_section(lines, "File path")
    file_path_text = parse_text_section(lines, "File path")
    claim = parse_text_section(lines, "Plain-English claim")
    assumptions = parse_text_section(lines, "Assumptions")
    why = parse_text_section(lines, "Why it matters")
    status = parse_text_section(lines, "Status")
    if "planned next step" in file_path_text.lower():
        resolved_file_path = file_path_text
    else:
        resolved_file_path = file_path[0] if file_path else file_path_text
    return {
        "card": path.stem,
        "title": title,
        "theorem_names": theorem_names,
        "file_path": resolved_file_path,
        "claim": claim,
        "assumptions": assumptions,
        "why": why,
        "status": status,
    }


def format_markdown_code(value: str) -> str:
    if not value or value == "TODO":
        return value or "TODO"
    if "`" in value:
        return value
    return f"`{value}`"


def theorem_inventory(proof_home: Path) -> dict[str, list[str]]:
    inventory: dict[str, list[str]] = {}
    if not proof_home.exists():
        return inventory
    for lean_file in sorted(proof_home.rglob("*.lean")):
        rel = lean_file.relative_to(proof_home).as_posix()
        inventory[rel] = THEOREM_RE.findall(lean_file.read_text(encoding="utf-8"))
    return inventory


def verify(card: dict[str, object], proof_home: Path, inventory: dict[str, list[str]]) -> str:
    file_path = str(card["file_path"])
    theorem_names = [name for name in card["theorem_names"] if name != "not yet formalized"]
    if not file_path or file_path.startswith("planned next step"):
        return "TODO: planned next formalization step"
    rel = file_path
    for prefix in ("formal/lean/", "carf-proofs/"):
        if rel.startswith(prefix):
            rel = rel.split(prefix, 1)[1]
            break
    if rel not in inventory:
        return "TODO: file not found in configured proof home"
    missing = [name for name in theorem_names if name not in inventory[rel]]
    if missing:
        return "TODO: theorem name(s) not found in configured proof home: " + ", ".join(missing)
    return "verified against configured proof home"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--proof-home", "--proof-repo", dest="proof_home", default="")
    parser.add_argument("--proof-fingerprint", default="")
    parser.add_argument("--module-map", required=True)
    parser.add_argument("--cards", required=True)
    parser.add_argument("--md-out", required=True)
    parser.add_argument("--json-out", required=True)
    args = parser.parse_args()

    cards_dir = Path(args.cards)
    proof_home = Path(args.proof_home).expanduser().resolve() if args.proof_home else Path("__missing__")
    inventory = theorem_inventory(proof_home) if args.proof_home else {}

    cards = [parse_card(path) for path in sorted(cards_dir.glob("*.md")) if path.name != "theorem_index.md"]
    for card in cards:
        card["verification"] = verify(card, proof_home, inventory)

    Path(args.json_out).write_text(json.dumps(cards, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Theorem Crosswalk",
        "",
        f"- source module map: `{args.module_map}`",
        f"- proof home configured: `{args.proof_home or 'not configured'}`",
        f"- proof home fingerprint: `{args.proof_fingerprint or 'not configured'}`",
        "",
        "| Manuscript claim | Lean theorem name(s) | Lean file/module | Assumptions | Why it matters | Verification |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for card in cards:
        lines.append(
            "| {claim} | {theorems} | {file} | {assumptions} | {why} | {verification} |".format(
                claim=card["claim"] or card["title"],
                theorems=", ".join(card["theorem_names"]) or "TODO",
                file=format_markdown_code(str(card["file_path"])),
                assumptions=card["assumptions"] or "TODO",
                why=card["why"] or "TODO",
                verification=card["verification"],
            )
        )
    Path(args.md_out).write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
