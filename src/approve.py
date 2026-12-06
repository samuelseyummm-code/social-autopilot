"""Gibt ein Video frei: python src/approve.py <id>   (oder: all)

Ändert nur die Zeile 'approved:' im passenden Block, Kommentare bleiben erhalten.
"""
from __future__ import annotations

import re
import sys

from common import POSTS_FILE


def main(target: str) -> None:
    text = POSTS_FILE.read_text(encoding="utf-8")
    blocks = re.split(r"(?m)^(?=- id:)", text)
    changed = 0
    for i, block in enumerate(blocks):
        m = re.match(r"- id:\s*(\S+)", block)
        if not m or (target != "all" and m.group(1) != target):
            continue
        if re.search(r"(?m)^\s+approved:", block):
            new = re.sub(r"(?m)^(\s+approved:)\s*\S+", r"\1 true", block)
        else:
            new = block.rstrip("\n") + "\n  approved: true\n"
        if new != block:
            blocks[i] = new
            changed += 1
    if not changed and target != "all":
        sys.exit(f"Kein Video mit ID '{target}' gefunden (oder schon freigegeben).")
    POSTS_FILE.write_text("".join(blocks), encoding="utf-8")
    print(f"{changed} Video(s) freigegeben.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
