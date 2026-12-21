#!/usr/bin/env python3
"""Prepare sing-box-lx libbox build for official SFA.

1.14: patches cmd/internal/build_libbox/main.go to restore upstream tags
(`with_clash_api`, `with_usbip`), drop `with_lx_command` (so official SFA keeps
full config-ordered group lists instead of LxBox's truncated/reordered ones),
and skip libbox-legacy.aar.

1.15+: upstream builds libbox with sing-ffi from experimental/libbox/ffi.json.
The workflow invokes `make -f Makefile.lx lx-libbox` with tag overrides instead,
so this script only verifies the new layout and leaves files untouched.
"""

import argparse
import pathlib
import sys


def patch_shell_session_compat(box_dir: pathlib.Path) -> None:
    """Keep lx libbox API compatible with current SFA.

    Both 1.14 and 1.15 lx libbox ShellSession interfaces lack StderrFD(),
    while current SFA implements and calls it. Add a stub that reports no
    stderr descriptor so the generated bindings match SFA without touching
    app code.
    """
    ssh_shell = box_dir / "experimental/libbox/ssh_shell.go"
    text = ssh_shell.read_text(encoding="utf-8")
    if "StderrFD()" not in text:
        if "MasterFD() int32" not in text:
            raise RuntimeError(f"Could not find MasterFD in {ssh_shell}")
        text = text.replace("MasterFD() int32", "MasterFD() int32\n\tStderrFD() int32", 1)
        ssh_shell.write_text(text, encoding="utf-8")
        print(f"[patched] {ssh_shell} (ShellSession.StderrFD)")

    native = box_dir / "experimental/libbox/native_shell_session.go"
    text = native.read_text(encoding="utf-8")
    if "nativeShellSession) StderrFD()" not in text:
        marker = "func (s *nativeShellSession) Resize("
        if marker not in text:
            raise RuntimeError(f"Could not find Resize marker in {native}")
        stub = "func (s *nativeShellSession) StderrFD() int32 {\n\treturn -1\n}\n\n"
        text = text.replace(marker, stub + marker, 1)
        native.write_text(text, encoding="utf-8")
        print(f"[patched] {native} (nativeShellSession.StderrFD)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("box_dir", type=pathlib.Path, help="Path to sing-box-lx checkout")
    args = parser.parse_args()

    target = args.box_dir / "cmd/internal/build_libbox/main.go"
    if not target.is_file():
        ffi_config = args.box_dir / "experimental/libbox/ffi.json"
        makefile_lx = args.box_dir / "Makefile.lx"
        if ffi_config.is_file() and makefile_lx.is_file():
            patch_shell_session_compat(args.box_dir)
            print(f"[patched] sing-ffi libbox build detected ({ffi_config}, {makefile_lx})")
            return 0
        raise FileNotFoundError(f"Expected file not found: {target}")

    patch_shell_session_compat(args.box_dir)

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
