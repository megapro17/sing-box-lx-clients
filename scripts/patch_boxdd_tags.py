#!/usr/bin/env python3
"""Enable pure-Go sing-box-lx protocol tags (xhttp, awg, trusttunnel) in build_boxdd
without enabling with_lx_command (so SFL/SFW keep full config-ordered group lists)."""

import argparse
import pathlib
import sys

EXTRA_TAGS = ["with_xhttp", "with_awg", "with_trusttunnel"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("box_dir", type=pathlib.Path, help="Path to sing-box-lx checkout")
    args = parser.parse_args()

    target = args.box_dir / "cmd/internal/build_boxdd/main.go"
    if not target.is_file():
        raise FileNotFoundError(f"Expected file not found: {target}")

    text = target.read_text(encoding="utf-8")
    marker = 'tags := strings.Split(strings.TrimSpace(string(content)), ",")'
    if marker not in text:
        raise RuntimeError(f"Could not find buildTags marker in {target}")

    if "with_xhttp" in text:
        print(f"[unchanged] {target}")
        return 0

    tags_literal = ", ".join(f'"{t}"' for t in EXTRA_TAGS)
    replacement = f"{marker}\n\ttags = append(tags, {tags_literal})"
    text = text.replace(marker, replacement, 1)
    target.write_text(text, encoding="utf-8")
    print(f"[patched] {target} (+{', '.join(EXTRA_TAGS)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
