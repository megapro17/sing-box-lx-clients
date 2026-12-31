#!/usr/bin/env python3
"""Unit tests for lx versionCode encoding and SFA updater patches."""

import pathlib
import re
import sys
import tempfile
import unittest

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import generate_release_notes  # noqa: E402
from patches.boxdd_tags import patch_boxdd_tags  # noqa: E402
from patches.boxdd_tun import (  # noqa: E402
    ROUTING_MARK_NEW_114,
    ROUTING_MARK_NEW_RC18,
    ROUTING_MARK_OLD_114,
    ROUTING_MARK_OLD_RC18,
    patch_routing_mark_text,
)
from patches.sfa_build import (  # noqa: E402
    encode_lx_version_code,
    patch_build_gradle,
    patch_strings_xml,
    patch_version_properties,
)
from patches.sfa_updates import (  # noqa: E402
    patch_update_checker,
    patch_update_dialog,
    patch_update_state,
)

FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures"
UPDATE_REPO = "megapro17/sing-box-lx-clients"


def old_encode(version: str) -> int:
    """Previous 2-bit-revision encoding, kept to check backwards ordering."""
    trimmed = version.strip().removeprefix("v")
    core_text, _, pre_text = trimmed.partition("-")
    core = [int(p) for p in core_text.split(".")]
    while len(core) < 3:
        core.append(0)
    major, minor, patch = core[:3]
    tokens = [t for t in re.split(r"[.-]", pre_text) if t]
    index = 0
    lx_number = 0
    if index + 1 < len(tokens) and tokens[index].lower() == "lx" and tokens[index + 1].isdigit():
        lx_number = int(tokens[index + 1])
        index += 2
    stage = 3
    stage_number = 0
    values = {"alpha": 0, "beta": 1, "rc": 2}
    if index < len(tokens) and tokens[index].lower() in values:
        stage = values[tokens[index].lower()]
        index += 1
        if index < len(tokens) and tokens[index].isdigit():
            stage_number = int(tokens[index])
            index += 1
    revision = 0
    if index < len(tokens) and tokens[index].startswith("r") and tokens[index][1:].isdigit():
        revision = int(tokens[index][1:])
    return (
        ((((((major << 5) | minor) << 4) | patch) << 8 | lx_number) << 2 | stage)
        << 7
        | stage_number
    ) << 2 | revision


def previous_encode(version: str) -> int:
    """Deployed layout before the current one (3 major bits, 3 revision bits)."""
    trimmed = version.strip().removeprefix("v")
    core_text, _, pre_text = trimmed.partition("-")
    core = [int(p) for p in core_text.split(".")]
    while len(core) < 3:
        core.append(0)
    major, minor, patch = core[:3]
    tokens = [t for t in re.split(r"[.-]", pre_text) if t]
    index = 0
    lx_number = 0
    if index + 1 < len(tokens) and tokens[index].lower() == "lx" and tokens[index + 1].isdigit():
        lx_number = int(tokens[index + 1])
        index += 2
    stage = 3
    stage_number = 0
    values = {"alpha": 0, "beta": 1, "rc": 2}
    if index < len(tokens) and tokens[index].lower() in values:
        stage = values[tokens[index].lower()]
        index += 1
        if index < len(tokens) and tokens[index].isdigit():
            stage_number = int(tokens[index])
            index += 1
    revision = 0
    if index < len(tokens) and tokens[index].startswith("r") and tokens[index][1:].isdigit():
        revision = int(tokens[index][1:])
    return (
        ((((((major << 5) | minor) << 4) | patch) << 8 | lx_number) << 2 | stage)
        << 6
        | stage_number
    ) << 3 | revision


class VersionCodeTests(unittest.TestCase):
    RELEASED_ASCENDING = [
        "1.14.9-lx.55",
        "1.14.9-lx.56",
        "1.14.10-lx.58",
        "1.14.11-lx.61",
        "1.14.11-lx.61-r2",
        "1.14.11-lx.61-r3",
        "1.14.11-lx.61-r4",
        "1.14.11-lx.61-r7",
        "1.14.11-lx.62",
        "1.14.12-lx.64",
        "1.14.12-lx.65",
        "1.15.0-lx.1-rc.10-r2",
        "1.15.0-lx.1-rc.11",
        "1.15.0-lx.1-rc.12",
        "1.15.0-lx.1-rc.13",
        "1.15.0-lx.1-rc.13-r2",
        "1.15.0-lx.1-rc.13-r3",
        "1.15.0-lx.1-rc.14",
        "1.15.0-lx.1-rc.15",
        "1.15.0-lx.1-rc.16",
        "1.15.0-lx.1-rc.17",
        "1.15.0-lx.1-rc.18",
        "1.15.0-lx.1",
    ]

    def test_monotonic(self):
        codes = [encode_lx_version_code(v) for v in self.RELEASED_ASCENDING]
        for v, code in zip(self.RELEASED_ASCENDING, codes):
            self.assertGreaterEqual(code, 0, v)
            self.assertLess(code, 1 << 31, v)
        for a, b, ca, cb in zip(
            self.RELEASED_ASCENDING,
            self.RELEASED_ASCENDING[1:],
            codes,
            codes[1:],
        ):
            self.assertLess(ca, cb, f"{a} ({ca}) must be < {b} ({cb})")

    def test_revision_bits_do_not_collide(self):
        codes = [encode_lx_version_code(f"1.15.0-lx.1-rc.18-r{r}") for r in range(1, 16)]
        self.assertEqual(len(set(codes)), 15)
        self.assertEqual(codes, sorted(codes))

    def test_never_lower_than_old_schemes(self):
        for version in self.RELEASED_ASCENDING:
            code = encode_lx_version_code(version)
            self.assertGreaterEqual(code, old_encode(version), version)
            self.assertGreaterEqual(code, previous_encode(version), version)

    def test_current_layout_is_upgrade_over_previous(self):
        # Previous layout's entire major=1 range is below 2^29; the current
        # layout starts major=1 at 2^29, so new builds are always upgrades
        # over already published APKs (including r2/r3/r7 builds).
        for version in self.RELEASED_ASCENDING:
            self.assertGreater(
                encode_lx_version_code(version),
                previous_encode(version),
                version,
            )

    def test_new_builds_are_upgrades_over_r2(self):
        self.assertGreater(
            encode_lx_version_code("1.15.0-lx.1-rc.13-r3"),
            old_encode("1.15.0-lx.1-rc.13-r2"),
        )
        self.assertGreater(
            encode_lx_version_code("1.14.11-lx.61-r3"),
            old_encode("1.14.11-lx.61-r2"),
        )


class SfaBuildPatchTests(unittest.TestCase):
    def test_build_gradle_and_strings(self):
        gradle = (
            'android {\n'
            '    defaultConfig {\n'
            '        applicationId = "io.nekohasekai.sfa"\n'
            '    }\n'
            '    base.archivesName.set("SFA-${versionName}")\n'
            '}\n'
        )
        patched = patch_build_gradle(gradle, "io.nekohasekai.sfa.lx", "1.14.12-lx.65")
        self.assertIn('applicationId = "io.nekohasekai.sfa.lx"', patched)
        self.assertIn('base.archivesName.set("SFA-1.14.12-lx.65")', patched)
        self.assertEqual(patch_build_gradle(patched, "io.nekohasekai.sfa.lx", "1.14.12-lx.65"), patched)

        strings = '<resources>\n    <string name="app_name" translatable="false">sing-box</string>\n</resources>\n'
        patched_strings = patch_strings_xml(strings, "sing-box-lx")
        self.assertIn(">sing-box-lx</string>", patched_strings)
        self.assertEqual(patch_strings_xml(patched_strings, "sing-box-lx"), patched_strings)

    def test_version_properties(self):
        props = "VERSION_CODE=765\nVERSION_NAME=1.15.0-beta.7\n"
        patched, code = patch_version_properties(props, "1.14.12-lx.65", 1)
        self.assertEqual(code, encode_lx_version_code("1.14.12-lx.65"))
        self.assertIn(f"VERSION_CODE={code}", patched)
        self.assertIn("VERSION_NAME=1.14.12-lx.65", patched)
        self.assertEqual(patch_version_properties(patched, "1.14.12-lx.65", 1), (patched, code))

        patched_r3, code_r3 = patch_version_properties(props, "1.14.12-lx.65-r3", 3)
        self.assertGreater(code_r3, code)
        self.assertIn("VERSION_NAME=1.14.12-lx.65-r3", patched_r3)


class BoxddPatchTests(unittest.TestCase):
    def test_routing_mark_both_layouts(self):
        prefix = "before\n"
        suffix = "after\n"
        for old, new in (
            (ROUTING_MARK_OLD_RC18, ROUTING_MARK_NEW_RC18),
            (ROUTING_MARK_OLD_114, ROUTING_MARK_NEW_114),
        ):
            patched, action = patch_routing_mark_text(prefix + old + suffix)
            self.assertEqual(action, "patched")
            self.assertEqual(patched, prefix + new + suffix)
            self.assertEqual(patch_routing_mark_text(patched), (patched, "unchanged"))

    def test_boxdd_tags_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            target = root / "cmd/internal/build_boxdd/main.go"
            target.parent.mkdir(parents=True)
            marker = 'tags := strings.Split(strings.TrimSpace(string(content)), ",")'
            target.write_text(f"func build() {{\n\t{marker}\n}}\n", encoding="utf-8")
            patch_boxdd_tags(root)
            once = target.read_text(encoding="utf-8")
            self.assertIn('"with_xhttp", "with_awg", "with_trusttunnel", "with_lx_chain", "with_lx_impair"', once)
            patch_boxdd_tags(root)
            self.assertEqual(target.read_text(encoding="utf-8"), once)


class ReleaseNotesTests(unittest.TestCase):
    def test_trim(self):
        self.assertEqual(generate_release_notes.trim("  text \n"), "text")
        long_body = "x" * (generate_release_notes.MAX_BODY + 50)
        trimmed = generate_release_notes.trim(long_body)
        self.assertTrue(trimmed.startswith("x" * generate_release_notes.MAX_BODY))
        self.assertLessEqual(len(trimmed), generate_release_notes.MAX_BODY + 120)
        self.assertIn("truncated", trimmed)

    def test_extract_changelog_rc_style(self):
        body = (
            "**sing-box-lx 1.15.0-lx.1-rc.18** — summary.\n\n"
            "| System | Download |\n|---|---|\n"
            "| Windows | [x64](https://example.com/win.zip) |\n\n"
            "### What's new in this release\n\n"
            "2026-12-30. Кратко о релизе.\n\n"
            "- 🐛 **Fix** (`code`)\n"
            "  - Было: old\n\n"
            "---\n\nConfig reference: [docs](https://example.com).\n\n"
            "<details>\n<summary>Binaries</summary>\n\n"
            "Drop-in binaries text.\n\n</details>\n"
        )
        notes = generate_release_notes.extract_changelog(body)
        self.assertTrue(notes.startswith("2026-12-30. Кратко о релизе."))
        self.assertIn("- 🐛 **Fix** (`code`)", notes)
        self.assertNotIn("| System |", notes)
        self.assertNotIn("Drop-in binaries", notes)

    def test_extract_changelog_stable_details_style(self):
        body = (
            "**sing-box-lx 1.14.12-lx.65** — summary.\n\n"
            "| System | Download |\n|---|---|\n| Linux | x64 |\n\n"
            "<details open>\n<summary><h2>🇬🇧 English</h2></summary>\n\n"
            "## 🆕 New\n\nEnglish only.\n</details>\n\n"
            "<details open>\n<summary><h2>🇷🇺 Русский</h2></summary>\n\n"
            "## 🆕 Новое\n\n- 🔏 **Русский текст.**\n</details>\n\n"
            "<details>\n<summary>Binaries</summary>\n\nDrop-in.\n</details>\n"
        )
        notes = generate_release_notes.extract_changelog(body)
        self.assertIn("## 🆕 Новое", notes)
        self.assertIn("- 🔏 **Русский текст.**", notes)
        self.assertNotIn("English only", notes)
        self.assertNotIn("Drop-in", notes)

    def test_extract_changelog_fallback_strips_table(self):
        body = (
            "Summary line.\n\n"
            "| a | b |\n|---|---|\n| 1 | 2 |\n\n"
            "Текст без заголовков.\n\n"
            "<details><summary>X</summary>hidden</details>\n\n"
            "Previous release: [old](https://example.com)\n"
        )
        notes = generate_release_notes.extract_changelog(body)
        self.assertIn("Summary line.", notes)
        self.assertIn("Текст без заголовков.", notes)
        self.assertNotIn("| a | b |", notes)
        self.assertNotIn("hidden", notes)
        self.assertNotIn("Previous release", notes)


class UpdateCheckerPatchTests(unittest.TestCase):
    def setUp(self):
        self.dev = (FIXTURES / "dev" / "GitHubUpdateChecker.kt").read_text(encoding="utf-8")
        self.main = (FIXTURES / "main" / "GitHubUpdateChecker.kt").read_text(encoding="utf-8")

    def assert_patched(self, text: str):
        self.assertIn(f'repos/{UPDATE_REPO}/releases', text)
        self.assertNotIn('"$RELEASES_URL/latest"', text)
        self.assertNotIn("?per_page=3", text)
        self.assertEqual(text.count("$RELEASES_URL?per_page=100"), 2)
        self.assertIn("json.decodeFromString<List<GitHubRelease>>(content)", text)
        self.assertIn("val supportedAbis = Build.SUPPORTED_ABIS", text)
        self.assertIn("val apkAsset = supportedAbis.asSequence()", text)
        self.assertIn('apkAssets.firstOrNull { it.name.endsWith("-$abi.apk") }', text)
        self.assertIn('?: apkAssets.firstOrNull { it.name.endsWith("-universal.apk") }', text)
        self.assertIn("private fun compareVersions(", text)
        self.assertIn("candidate.assets.any { it.name == METADATA_FILENAME }", text)
        self.assertIn("candidate.assets.any { it.name.endsWith(\".apk\") }", text)

    def test_dev_and_main(self):
        for original in (self.dev, self.main):
            patched = patch_update_checker(original, UPDATE_REPO)
            self.assert_patched(patched)
            # Idempotent.
            self.assertEqual(patch_update_checker(patched, UPDATE_REPO), patched)

    def test_repatches_universal_first_asset(self):
        patched = patch_update_checker(self.dev, UPDATE_REPO)
        old_style = (
            "        val supportedAbis = Build.SUPPORTED_ABIS\n"
            "        val apkAsset = apkAssets.find { it.name.endsWith(\"-universal.apk\") }\n"
            "            ?: apkAssets.firstOrNull { asset ->\n"
            "                supportedAbis.any { abi -> asset.name.contains(\"-$abi.apk\") }\n"
            "            }\n"
            "            ?: apkAssets.firstOrNull()\n"
        )
        universal_first = re.sub(
            r"        val supportedAbis = Build\.SUPPORTED_ABIS\n.*?\?: apkAssets\.firstOrNull\(\)\n",
            old_style,
            patched,
            count=1,
            flags=re.S,
        )
        self.assertIn("apkAssets.find { it.name.endsWith(\"-universal.apk\") }", universal_first)
        repatched = patch_update_checker(universal_first, UPDATE_REPO)
        self.assert_patched(repatched)
        self.assertNotIn("apkAssets.find", repatched)

    def test_repatches_asset_order_abi_selection(self):
        patched = patch_update_checker(self.dev, UPDATE_REPO)
        abi_any_style = (
            "        val supportedAbis = Build.SUPPORTED_ABIS\n"
            "        // Prefer the ABI-specific APK (40 MB vs 128 MB universal): faster download\n"
            "        // and fewer OEM package-installer edge cases. Universal is the fallback.\n"
            "        val apkAsset = apkAssets.firstOrNull { asset ->\n"
            "            supportedAbis.any { abi -> asset.name.endsWith(\"-$abi.apk\") }\n"
            "        } ?: apkAssets.firstOrNull { it.name.endsWith(\"-universal.apk\") }\n"
            "            ?: apkAssets.firstOrNull()\n"
        )
        asset_order = re.sub(
            r"        val supportedAbis = Build\.SUPPORTED_ABIS\n.*?\?: apkAssets\.firstOrNull\(\)\n",
            abi_any_style,
            patched,
            count=1,
            flags=re.S,
        )
        self.assertIn("supportedAbis.any", asset_order)
        repatched = patch_update_checker(asset_order, UPDATE_REPO)
        self.assert_patched(repatched)
        self.assertNotIn("supportedAbis.any", repatched)


class UpdateDialogPatchTests(unittest.TestCase):
    def test_theme_colors_for_code_and_links(self):
        original = (
            "                    MarkdownText(\n"
            "                        markdown = processedNotes,\n"
            "                        style = MaterialTheme.typography.bodySmall.copy(\n"
            "                            color = MaterialTheme.colorScheme.onSurfaceVariant,\n"
            "                        ),\n"
            "                    )\n"
        )
        patched = patch_update_dialog(original)
        self.assertIn(
            "syntaxHighlightColor = MaterialTheme.colorScheme.surfaceVariant",
            patched,
        )
        self.assertIn(
            "syntaxHighlightTextColor = MaterialTheme.colorScheme.onSurfaceVariant",
            patched,
        )
        self.assertIn("linkColor = MaterialTheme.colorScheme.primary", patched)
        self.assertEqual(patch_update_dialog(patched), patched)

    def test_missing_block_raises(self):
        with self.assertRaises(RuntimeError):
            patch_update_dialog("unrelated text")


class UpdateStatePatchTests(unittest.TestCase):
    def test_both_branches(self):
        for branch in ("dev", "main"):
            original = (FIXTURES / branch / "UpdateState.kt").read_text(encoding="utf-8")
            patched = patch_update_state(original)
            self.assertIn("previous.versionCode != info.versionCode", patched)
            self.assertIn("Settings.cachedApkPath = \"\"", patched)
            self.assertIn(
                "    private fun clearCache() {\n        cachedApkFile.value = null\n",
                patched,
            )
            self.assertEqual(patch_update_state(patched), patched)


if __name__ == "__main__":
    unittest.main()
