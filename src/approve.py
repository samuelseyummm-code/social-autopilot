"""Gibt ein Video frei: python src/approve.py <id>   (oder: all)
Lehnt ein Video ab:   python src/approve.py reject:<id>   (wird dann nie gepostet)

Ändert nur die Zeile 'approved:' im passenden Block, Kommentare bleiben erhalten.
"""
from __future__ import annotations

import re
import sys

from common import POSTS_FILE


def main(target: str) -> None:
    reject = target.startswith("reject:")
    if reject:
        target = target.split(":", 1)[1]
    key, value = ("skip", "true") if reject else ("approved", "true")
    text = POSTS_FILE.read_text(encoding="utf-8")
    blocks = re.split(r"(?m)^(?=- id:)", text)
    changed = 0
    for i, block in enumerate(blocks):
        m = re.match(r"- id:\s*(\S+)", block)
        if not m or (target != "all" and m.group(1) != target):
            continue
        if re.search(rf"(?m)^\s+{key}:", block):
            new = re.sub(rf"(?m)^(\s+{key}:)\s*\S+", rf"\1 {value}", block)
        else:
            new = block.rstrip("\n") + f"\n  {key}: {value}\n"
        if new != block:
            blocks[i] = new
            changed += 1
    if not changed and target != "all":
        sys.exit(f"Kein Video mit ID '{target}' gefunden (oder schon freigegeben).")
    POSTS_FILE.write_text("".join(blocks), encoding="utf-8")
    print(f"{changed} Video(s) {'abgelehnt' if reject else 'freigegeben'}.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
