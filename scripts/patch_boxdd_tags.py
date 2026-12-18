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
    parser.add_argument(
        "--update-repo",
        default=None,
        help="GitHub owner/repo for desktop auto-updater (replaces SagerNet/sing-box)",
    )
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
    else:
        tags_literal = ", ".join(f'"{t}"' for t in EXTRA_TAGS)
        replacement = f"{marker}\n\ttags = append(tags, {tags_literal})"
        text = text.replace(marker, replacement, 1)
        target.write_text(text, encoding="utf-8")
        print(f"[patched] {target} (+{', '.join(EXTRA_TAGS)})")

    # Ignore tun.auto_redirect on non-Linux platforms (so one config works on Linux/Android/Windows)
    tun_inbound = args.box_dir / "protocol/tun/inbound.go"
    if not tun_inbound.is_file():
        raise FileNotFoundError(f"Expected file not found: {tun_inbound}")
    tun_text = tun_inbound.read_text(encoding="utf-8")
    old_block = (
        '\tif options.AutoRedirect {\n'
        '\t\tif !options.AutoRoute {\n'
        '\t\t\treturn nil, E.New("`auto_route` is required by `auto_redirect`")\n'
        '\t\t}\n'
        '\t\tif !C.IsLinux {'
    )
    new_block = (
        '\tif options.AutoRedirect && C.IsLinux {\n'
        '\t\tif !options.AutoRoute {\n'
        '\t\t\treturn nil, E.New("`auto_route` is required by `auto_redirect`")\n'
        '\t\t}\n'
        '\t\tif !C.IsLinux {'
    )
    if "if options.AutoRedirect && C.IsLinux {" in tun_text:
        print(f"[unchanged] {tun_inbound}")
    elif old_block in tun_text:
        tun_inbound.write_text(tun_text.replace(old_block, new_block, 1), encoding="utf-8")
        print(f"[patched] {tun_inbound} (ignore auto_redirect on non-Linux)")
    else:
        raise RuntimeError(f"Could not find AutoRedirect block in {tun_inbound}")

    # Ignore tun.multi_queue on non-Linux / platform-interface platforms
    mq_old = (
        '\tif options.MultiQueue {\n'
        '\t\tif !C.IsLinux || usePlatformInterface {\n'
        '\t\t\treturn nil, E.New("`multi_queue` is only supported on Linux")\n'
        '\t\t}'
    )
    mq_new = (
        '\tif options.MultiQueue && C.IsLinux && !usePlatformInterface {\n'
        '\t\tif !C.IsLinux || usePlatformInterface {\n'
        '\t\t\treturn nil, E.New("`multi_queue` is only supported on Linux")\n'
        '\t\t}'
    )
    tun_text = tun_inbound.read_text(encoding="utf-8")
    if "if options.MultiQueue && C.IsLinux && !usePlatformInterface {" in tun_text:
        print(f"[unchanged] {tun_inbound} (multi_queue)")
    elif mq_old in tun_text:
        tun_inbound.write_text(tun_text.replace(mq_old, mq_new, 1), encoding="utf-8")
        print(f"[patched] {tun_inbound} (ignore multi_queue on non-Linux)")
    else:
        raise RuntimeError(f"Could not find MultiQueue block in {tun_inbound}")

    if args.update_repo:
        updates_ts = args.box_dir / "clients/desktop/src/main/updates.ts"
        if not updates_ts.is_file():
            raise FileNotFoundError(f"Expected file not found: {updates_ts}")
        updates_text = updates_ts.read_text(encoding="utf-8")
        old_url = "https://api.github.com/repos/SagerNet/sing-box/releases"
        new_url = f"https://api.github.com/repos/{args.update_repo}/releases"
        if new_url in updates_text:
            print(f"[unchanged] {updates_ts}")
        elif old_url in updates_text:
            updates_ts.write_text(updates_text.replace(old_url, new_url, 1), encoding="utf-8")
            print(f"[patched] {updates_ts} (RELEASES_URL -> {args.update_repo})")
        else:
            raise RuntimeError(f"Could not find RELEASES_URL in {updates_ts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
