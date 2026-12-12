#!/usr/bin/env python3
"""Apply minimal sing-box-lx compatibility patches to SagerNet/sing-box-for-android."""

import argparse
import pathlib
import re
import sys


def patch_file(path: pathlib.Path, fn) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"Expected file not found: {path}")
    original = path.read_text(encoding="utf-8")
    updated = fn(original)
    if updated != original:
        path.write_text(updated, encoding="utf-8")
        print(f"[patched] {path}")
    else:
        print(f"[unchanged] {path}")


def patch_build_gradle(text: str, app_id: str, lx_version: str | None) -> str:
    text, count = re.subn(
        r'applicationId\s*=\s*"[^"]+"',
        f'applicationId = "{app_id}"',
        text,
        count=1,
    )
    if count != 1:
        raise RuntimeError("Could not find applicationId in app/build.gradle.kts")

    if lx_version:
        archives_expr = f'base.archivesName.set("SFA-{lx_version}")'
    else:
        archives_expr = 'base.archivesName.set("SFA-${versionName}-lx")'

    text, count = re.subn(
        r'base\.archivesName\.set\("[^"]+"\)',
        archives_expr,
        text,
        count=1,
    )
    if count != 1:
        raise RuntimeError("Could not find base.archivesName.set(...) in app/build.gradle.kts")
    return text


def patch_strings_xml(text: str, app_name: str) -> str:
    text, count = re.subn(
        r'(<string\s+name="app_name"[^>]*>)[^<]*(</string>)',
        rf"\g<1>{app_name}\g<2>",
        text,
        count=1,
    )
    if count != 1:
        raise RuntimeError("Could not find app_name in strings.xml")
    return text


def patch_command_client(text: str) -> str:
    if "fun writeDNSQuery(" in text:
        return text
    pattern = r"(private inner class ClientHandler\([^)]*\)\s*:\s*CommandClientHandler\s*\{)"
    replacement = (
        r"\1\n"
        r"        override fun writeDNSQuery(query: io.nekohasekai.libbox.DnsQuery?) {}\n"
    )
    text, count = re.subn(pattern, replacement, text, count=1)
    if count != 1:
        raise RuntimeError("Could not inject writeDNSQuery stub into CommandClient.kt")
    return text


def patch_groups_viewmodel(text: str) -> str:
    if "client.getGroup(goGroup.tag)" in text:
        return text
    pattern = (
        r"(val currentByTag = currentGroups\.associateBy \{ it\.tag \}\n)"
        r"(\s*val mergedGroups = newGroups\.map \{ goGroup ->\n)"
        r"(\s*val converted = Group\(goGroup\))"
    )
    replacement = (
        r"\1"
        r"            val standaloneClient = runCatching { CommandTarget.standaloneClient() }.getOrNull()\n"
        r"\2"
        r"                val fullGroup = standaloneClient?.let { client ->\n"
        r"                    runCatching { client.getGroup(goGroup.tag) }.getOrNull()\n"
        r"                } ?: goGroup\n"
        r"                val converted = Group(fullGroup)"
    )
    text, count = re.subn(pattern, replacement, text, count=1)
    if count != 1:
        raise RuntimeError("Could not patch updateGroups in GroupsViewModel.kt")
    return text


def patch_version_properties(text: str, lx_version: str | None, rev: int) -> str:
    if rev > 1:
        def bump_code(match: re.Match) -> str:
            return f"VERSION_CODE={int(match.group(1)) + (rev - 1)}"

        text, count = re.subn(r"^VERSION_CODE=(\d+)", bump_code, text, count=1, flags=re.MULTILINE)
        if count != 1:
            raise RuntimeError("Could not find VERSION_CODE in version.properties")

    if lx_version:
        text, count = re.subn(
            r"^VERSION_NAME=.*$",
            f"VERSION_NAME={lx_version}",
            text,
            count=1,
            flags=re.MULTILINE,
        )
        if count != 1:
            raise RuntimeError("Could not find VERSION_NAME in version.properties")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sfa_dir", type=pathlib.Path, help="Path to sing-box-for-android checkout")
    parser.add_argument("--app-id", default="io.nekohasekai.sfa.lx", help="Android applicationId")
    parser.add_argument("--app-name", default="sing-box-lx", help="Android launcher app_name")
    parser.add_argument("--lx-version", default=None, help="Release version for APK naming and VERSION_NAME")
    parser.add_argument("--rev", type=int, default=1, help="Release revision (>=1); bumps VERSION_CODE by rev-1")
    parser.add_argument(
        "--skip-groups-patch",
        action="store_true",
        help="Skip GroupsViewModel.kt patch (not needed when libbox.aar is built without with_lx_command)",
    )
    args = parser.parse_args()

    root: pathlib.Path = args.sfa_dir
    patch_file(
        root / "version.properties",
        lambda t: patch_version_properties(t, args.lx_version, args.rev),
    )
    patch_file(
        root / "app/build.gradle.kts",
        lambda t: patch_build_gradle(t, args.app_id, args.lx_version),
    )
    patch_file(
        root / "app/src/main/res/values/strings.xml",
        lambda t: patch_strings_xml(t, args.app_name),
    )
    patch_file(
        root / "app/src/main/java/io/nekohasekai/sfa/utils/CommandClient.kt",
        patch_command_client,
    )
    if not args.skip_groups_patch:
        patch_file(
            root / "app/src/main/java/io/nekohasekai/sfa/compose/screen/dashboard/groups/GroupsViewModel.kt",
            patch_groups_viewmodel,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
