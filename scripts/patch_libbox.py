#!/usr/bin/env python3
"""Patch Leadaxe/sing-box-lx cmd/internal/build_libbox/main.go for official SFA:
1. Restore upstream SagerNet tags omitted by Leadaxe (`with_clash_api`, `with_usbip`)
   so the Android core matches upstream SFA capabilities + lx protocols.
2. Drop `with_lx_command` so libbox uses standard config-ordered group lists
   instead of LxBox's 10-item truncated/reordered readGroupListLx.
3. Skip building libbox-legacy.aar (Android 5 / SDK 21) since we only build
   modern SDK 24+ APKs, cutting gomobile bind time in half.
"""

import argparse
import pathlib
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("box_dir", type=pathlib.Path, help="Path to sing-box-lx checkout")
    args = parser.parse_args()

    target = args.box_dir / "cmd/internal/build_libbox/main.go"
    if not target.is_file():
        raise FileNotFoundError(f"Expected file not found: {target}")

    text = target.read_text(encoding="utf-8")
    changed = False

    lx_cmd_line = '\tsharedTags = append(sharedTags, "with_lx_command")'
    upstream_restore = '\tsharedTags = append(sharedTags, "with_clash_api", "with_usbip")'
    if lx_cmd_line in text:
        text = text.replace(
            lx_cmd_line,
            f'\t// removed for official SFA: sharedTags = append(sharedTags, "with_lx_command")\n{upstream_restore}',
            1,
        )
        changed = True
        print(f"[patched] {target} (removed with_lx_command, restored with_clash_api + with_usbip)")
    elif upstream_restore in text:
        print(f"[unchanged] {target} (tags already patched)")
    else:
        raise RuntimeError(f"Could not find with_lx_command line in {target}")

    legacy_marker = "\t// Build legacy variant (SDK 21, no naive outbound)"
    skip_marker = "\treturn // skip legacy SDK 21 build"
    if skip_marker in text:
        print(f"[unchanged] {target} (legacy build already skipped)")
    elif legacy_marker in text:
        text = text.replace(legacy_marker, f"{skip_marker}\n{legacy_marker}", 1)
        changed = True
        print(f"[patched] {target} (skip libbox-legacy.aar)")
    else:
        raise RuntimeError(f"Could not find legacy build marker in {target}")

    if changed:
        target.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
