#!/usr/bin/env python3
"""Apply minimal sing-box-lx compatibility patches to SagerNet/sing-box-for-android."""

import argparse
import json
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
    is_ffi = "newCommandClient" in text
    if "fun writeDNSQuery(" not in text:
        # sing-ffi bindings (SFA 1.15 dev+, functions like newCommandClient) expose
        # DnsQuery as a non-null value type; old gomobile bindings used DnsQuery?.
        query_type = (
            "io.nekohasekai.libbox.DnsQuery"
            if is_ffi
            else "io.nekohasekai.libbox.DnsQuery?"
        )
        pattern = r"(private\s+(?:inner\s+)?class\s+ClientHandler\([^)]*\)\s*:\s*CommandClientHandler\s*\{)"
        replacement = (
            r"\1\n"
            rf"        override fun writeDNSQuery(query: {query_type}) {{}}\n"
        )
        text, count = re.subn(pattern, replacement, text, count=1)
        if count != 1:
            raise RuntimeError("Could not inject writeDNSQuery stub into CommandClient.kt")
    if is_ffi and "dnsIncludeAnswers" not in text:
        # sing-box-lx adds two extra CommandClientOptions fields.
        match = re.search(r"^(\s*)statusInterval = .*$", text, flags=re.MULTILINE)
        if match is None:
            raise RuntimeError("Could not find statusInterval in CommandClientOptions")
        indent = match.group(1)
        addition = (
            f"\n{indent}dnsIncludeAnswers = false,"
            f"\n{indent}includeRefused = false,"
        )
        text = text[: match.end()] + addition + text[match.end() :]
    return text


def patch_setup_options(text: str) -> str:
    if "oomMemoryLimitHeap" in text:
        return text
    match = re.search(r"^(\s*)oomMemoryLimit = .*$", text, flags=re.MULTILINE)
    if match is None:
        return text
    indent = match.group(1)
    addition = f"\n{indent}oomMemoryLimitHeap = false,"
    return text[: match.end()] + addition + text[match.end() :]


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


def encode_lx_version_code(version: str) -> int:
    """Deterministic Android versionCode that is monotonic for lx release tags.

    SFA's upstream VERSION_CODE stays constant between lx rc releases, which broke
    update cache invalidation and the "update available" dialog deduplication.
    Pack major/minor/patch, lx build number, prerelease stage/number and -rN into
    31 bits (Android's versionCode limit is 2.1B).
    """
    trimmed = version.strip()
    if trimmed.startswith("v"):
        trimmed = trimmed[1:]
    core_text, _, pre_text = trimmed.partition("-")
    core = []
    for part in core_text.split("."):
        digits = ""
        for char in part:
            if not char.isdigit():
                break
            digits += char
        core.append(int(digits) if digits else 0)
    while len(core) < 3:
        core.append(0)
    major, minor, patch = core[0], core[1], core[2]

    tokens = [token for token in re.split(r"[.-]", pre_text) if token]
    index = 0
    lx_number = 0
    if index + 1 < len(tokens) and tokens[index].lower() == "lx" and tokens[index + 1].isdigit():
        lx_number = int(tokens[index + 1])
        index += 2

    # Stage ordering: alpha < beta < rc < final (stable).
    stage = 3
    stage_number = 0
    stage_values = {"alpha": 0, "beta": 1, "rc": 2}
    if index < len(tokens) and tokens[index].lower() in stage_values:
        stage = stage_values[tokens[index].lower()]
        index += 1
        if index < len(tokens) and tokens[index].isdigit():
            stage_number = int(tokens[index])
            index += 1

    revision = 0
    if index < len(tokens) and re.fullmatch(r"r\d+", tokens[index].lower()):
        revision = int(tokens[index][1:])

    major = max(0, min(major, 7))
    minor = max(0, min(minor, 31))
    patch = max(0, min(patch, 15))
    lx_number = max(0, min(lx_number, 255))
    stage_number = max(0, min(stage_number, 127))
    revision = max(0, min(revision, 3))
    return (
        ((((((major << 5) | minor) << 4) | patch) << 8 | lx_number) << 2 | stage)
        << 7
        | stage_number
    ) << 2 | revision


def patch_version_properties(text: str, lx_version: str | None, rev: int) -> tuple[str, int]:
    match = re.search(r"^VERSION_CODE=(\d+)", text, flags=re.MULTILINE)
    if not match:
        raise RuntimeError("Could not find VERSION_CODE in version.properties")
    upstream_code = int(match.group(1))
    if lx_version:
        version_code = encode_lx_version_code(lx_version)
    else:
        version_code = upstream_code + max(0, rev - 1)
    if version_code != upstream_code:
        text, count = re.subn(
            r"^VERSION_CODE=\d+",
            f"VERSION_CODE={version_code}",
            text,
            count=1,
            flags=re.MULTILINE,
        )
        if count != 1:
            raise RuntimeError("Could not update VERSION_CODE in version.properties")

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
    return text, version_code


ANDROID_VERSION_COMPARATOR = '''    // libbox.CompareSemver (badversion.Parse) drops everything after the first
    // "-lx.N" prerelease component, so 1.15.0-lx.1-rc.12 and -rc.13 look equal.
    // Compare lx tags ourselves, including rc ordering and -rN revisions.
    private fun compareVersions(left: String, right: String): Int {
        val (leftCore, leftPre) = splitVersion(left)
        val (rightCore, rightPre) = splitVersion(right)
        for (index in 0 until maxOf(leftCore.size, rightCore.size)) {
            val l = leftCore.getOrElse(index) { 0 }
            val r = rightCore.getOrElse(index) { 0 }
            if (l != r) return l.compareTo(r)
        }
        if (leftPre.isEmpty() && rightPre.isEmpty()) return 0
        if (leftPre.isEmpty()) return 1
        if (rightPre.isEmpty()) return -1
        val common = minOf(leftPre.size, rightPre.size)
        for (index in 0 until common) {
            val l = leftPre[index]
            val r = rightPre[index]
            val lNum = l.toLongOrNull()
            val rNum = r.toLongOrNull()
            val result = when {
                lNum != null && rNum != null -> lNum.compareTo(rNum)
                lNum != null -> -1
                rNum != null -> 1
                else -> l.compareTo(r)
            }
            if (result != 0) return result
        }
        if (leftPre.size == rightPre.size) return 0
        val longerPre = if (leftPre.size > rightPre.size) leftPre else rightPre
        val next = longerPre[common]
        val isRevision = next.length > 1 && next[0] == 'r' && next.drop(1).all { it.isDigit() }
        if (isRevision) {
            return if (leftPre.size > rightPre.size) 1 else -1
        }
        return if (leftPre.size > rightPre.size) -1 else 1
    }

    private fun splitVersion(version: String): Pair<List<Int>, List<String>> {
        val trimmed = version.trim().removePrefix("v")
        val separator = trimmed.indexOf('-')
        val coreText = if (separator >= 0) trimmed.substring(0, separator) else trimmed
        val prereleaseText = if (separator >= 0) trimmed.substring(separator + 1) else ""
        val core = coreText.split('.').map { part ->
            part.takeWhile { it.isDigit() }.toIntOrNull() ?: 0
        }
        val prerelease = if (prereleaseText.isEmpty()) {
            emptyList()
        } else {
            prereleaseText.split('.', '-').filter { it.isNotEmpty() }
        }
        return core to prerelease
    }

'''


def patch_update_checker(text: str, update_repo: str) -> str:
    old_url = "https://api.github.com/repos/SagerNet/sing-box/releases"
    new_url = f"https://api.github.com/repos/{update_repo}/releases"
    if new_url not in text:
        if old_url not in text:
            raise RuntimeError("Could not find RELEASES_URL in GitHubUpdateChecker.kt")
        text = text.replace(old_url, new_url, 1)

    if "$RELEASES_URL?per_page=3" in text:
        text = text.replace("$RELEASES_URL?per_page=3", "$RELEASES_URL?per_page=100", 1)

    old_asset = (
        "        val isLegacy = Build.VERSION.SDK_INT < Build.VERSION_CODES.M\n"
        "        val apkAsset = release.assets.find { asset ->\n"
        "            asset.name.endsWith(\".apk\") &&\n"
        "                !asset.name.contains(\"play\") &&\n"
        "                asset.name.contains(\"legacy-android-5\") == isLegacy\n"
        "        }\n"
    )
    new_asset = (
        "        val isLegacy = Build.VERSION.SDK_INT < Build.VERSION_CODES.M\n"
        "        val apkAssets = release.assets.filter { asset ->\n"
        "            asset.name.endsWith(\".apk\") &&\n"
        "                !asset.name.contains(\"play\") &&\n"
        "                asset.name.contains(\"legacy-android-5\") == isLegacy\n"
        "        }\n"
        "        val supportedAbis = Build.SUPPORTED_ABIS\n"
        "        val apkAsset = apkAssets.find { it.name.endsWith(\"-universal.apk\") }\n"
        "            ?: apkAssets.firstOrNull { asset ->\n"
        "                supportedAbis.any { abi -> asset.name.contains(\"-$abi.apk\") }\n"
        "            }\n"
        "            ?: apkAssets.firstOrNull()\n"
    )
    if new_asset not in text:
        if old_asset not in text:
            raise RuntimeError("Could not find APK asset selection in GitHubUpdateChecker.kt")
        text = text.replace(old_asset, new_asset, 1)

    if "private fun compareVersions(" not in text:
        anchor = "    fun checkUpdate(track: UpdateTrack, githubToken: String): UpdateInfo? {"
        if anchor not in text:
            raise RuntimeError("Could not find checkUpdate in GitHubUpdateChecker.kt")
        text = text.replace(anchor, ANDROID_VERSION_COMPARATOR + anchor, 1)
        replacements = [
            (
                "if (compareSemver(candidate.version, best.version)) candidate else best",
                "if (compareVersions(candidate.version, best.version) > 0) candidate else best",
            ),
            (
                "if (Libbox.compareSemver(candidate.version, best.version)) candidate else best",
                "if (compareVersions(candidate.version, best.version) > 0) candidate else best",
            ),
            (
                "if (!compareSemver(release.version, BuildConfig.VERSION_NAME)) {",
                "if (compareVersions(release.version, BuildConfig.VERSION_NAME) <= 0) {",
            ),
            (
                "if (!Libbox.compareSemver(release.version, BuildConfig.VERSION_NAME)) {",
                "if (compareVersions(release.version, BuildConfig.VERSION_NAME) <= 0) {",
            ),
        ]
        matched = 0
        for old, new in replacements:
            if old in text:
                text = text.replace(old, new, 1)
                matched += 1
        if matched < 2:
            raise RuntimeError("Could not find version comparison in GitHubUpdateChecker.kt")
        text = text.replace("import io.nekohasekai.libbox.compareSemver\n", "", 1)
        libbox_import = "import io.nekohasekai.libbox.Libbox\n"
        if libbox_import in text and "Libbox." not in text.replace(libbox_import, "", 1):
            text = text.replace(libbox_import, "", 1)
    return text


def patch_settings_screen(text: str, update_repo: str) -> str:
    old_url = "https://github.com/SagerNet/sing-box-for-android"
    new_url = f"https://github.com/{update_repo}"
    if new_url in text:
        return text
    if old_url not in text:
        raise RuntimeError("Could not find source code URL in SettingsScreen.kt")
    return text.replace(old_url, new_url, 1)


def patch_snowfall_activity(text: str) -> str:
    if "SnowfallOverlay()" in text:
        return text
    old_block = (
        "            setContent {\n"
        "                Theme {\n"
        "                    App()\n"
        "                }\n"
        "            }\n"
    )
    new_block = (
        "            setContent {\n"
        "                Theme {\n"
        "                    Box(modifier = Modifier.fillMaxSize()) {\n"
        "                        App()\n"
        "                        io.nekohasekai.sfa.compose.component.SnowfallOverlay()\n"
        "                    }\n"
        "                }\n"
        "            }\n"
    )
    if old_block not in text:
        raise RuntimeError("Could not find setContent/App block in MainActivity.kt")
    return text.replace(old_block, new_block, 1)


def patch_snowfall_overlay(root: pathlib.Path) -> None:
    source = pathlib.Path(__file__).resolve().parent / "overlays" / "Snowfall.kt"
    if not source.is_file():
        raise FileNotFoundError(f"Expected overlay source not found: {source}")
    target = root / "app/src/main/java/io/nekohasekai/sfa/compose/component/Snowfall.kt"
    target.parent.mkdir(parents=True, exist_ok=True)
    content = source.read_text(encoding="utf-8")
    if target.is_file() and target.read_text(encoding="utf-8") == content:
        print(f"[unchanged] {target}")
    else:
        target.write_text(content, encoding="utf-8")
        print(f"[patched] {target} (new-year snowfall overlay)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sfa_dir", type=pathlib.Path, help="Path to sing-box-for-android checkout")
    parser.add_argument("--app-id", default="io.nekohasekai.sfa.lx", help="Android applicationId")
    parser.add_argument("--app-name", default="sing-box-lx", help="Android launcher app_name")
    parser.add_argument("--lx-version", default=None, help="Release version for APK naming and VERSION_NAME")
    parser.add_argument("--rev", type=int, default=1, help="Release revision (>=1); bumps VERSION_CODE by rev-1")
    parser.add_argument(
        "--update-repo",
        default=None,
        help="GitHub owner/repo for in-app update checks (replaces SagerNet/sing-box)",
    )
    parser.add_argument(
        "--write-metadata",
        type=pathlib.Path,
        default=None,
        help="Optional path to write SFA-version-metadata.json with the final version_code",
    )
    parser.add_argument(
        "--skip-groups-patch",
        action="store_true",
        help="Skip GroupsViewModel.kt patch (not needed when libbox.aar is built without with_lx_command)",
    )
    args = parser.parse_args()

    root: pathlib.Path = args.sfa_dir
    version_props_path = root / "version.properties"
    if not version_props_path.is_file():
        raise FileNotFoundError(f"Expected file not found: {version_props_path}")
    orig_props = version_props_path.read_text(encoding="utf-8")
    updated_props, final_version_code = patch_version_properties(orig_props, args.lx_version, args.rev)
    if updated_props != orig_props:
        version_props_path.write_text(updated_props, encoding="utf-8")
        print(f"[patched] {version_props_path} (VERSION_CODE={final_version_code})")
    else:
        print(f"[unchanged] {version_props_path} (VERSION_CODE={final_version_code})")

    if args.write_metadata:
        args.write_metadata.parent.mkdir(parents=True, exist_ok=True)
        metadata = {"version_code": final_version_code}
        if args.lx_version:
            metadata["version_name"] = args.lx_version
        args.write_metadata.write_text(
            json.dumps(metadata) + "\n",
            encoding="utf-8",
        )
        print(f"[wrote] {args.write_metadata} ({metadata})")

    patch_file(
        root / "app/build.gradle.kts",
        lambda t: patch_build_gradle(t, args.app_id, args.lx_version),
    )
    patch_file(
        root / "app/src/main/res/values/strings.xml",
        lambda t: patch_strings_xml(t, args.app_name),
    )
    if args.update_repo:
        patch_file(
            root / "app/src/github/java/io/nekohasekai/sfa/vendor/GitHubUpdateChecker.kt",
            lambda t: patch_update_checker(t, args.update_repo),
        )
        patch_file(
            root / "app/src/main/java/io/nekohasekai/sfa/compose/screen/settings/SettingsScreen.kt",
            lambda t: patch_settings_screen(t, args.update_repo),
        )
    patch_file(
        root / "app/src/main/java/io/nekohasekai/sfa/utils/CommandClient.kt",
        patch_command_client,
    )
    patch_file(
        root / "app/src/main/java/io/nekohasekai/sfa/Application.kt",
        patch_setup_options,
    )
    patch_snowfall_overlay(root)
    patch_file(
        root / "app/src/main/java/io/nekohasekai/sfa/compose/MainActivity.kt",
        patch_snowfall_activity,
    )
    if not args.skip_groups_patch:
        patch_file(
            root / "app/src/main/java/io/nekohasekai/sfa/compose/screen/dashboard/groups/GroupsViewModel.kt",
            patch_groups_viewmodel,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
