#!/usr/bin/env python3
"""Unit tests for lx versionCode encoding and SFA updater patches."""

import pathlib
import re
import sys
import unittest

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from patches.sfa_build import encode_lx_version_code  # noqa: E402
from patches.sfa_updates import (  # noqa: E402
    patch_update_checker,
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
        "1.15.0-lx.1-rc.10-r2",
        "1.15.0-lx.1-rc.11",
        "1.15.0-lx.1-rc.12",
        "1.15.0-lx.1-rc.13",
        "1.15.0-lx.1-rc.13-r2",
        "1.15.0-lx.1-rc.13-r3",
        "1.15.0-lx.1-rc.14",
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
        self.assertEqual(len({encode_lx_version_code(f"1.15.0-lx.1-rc.13-r{r}") for r in range(1, 8)}), 7)

    def test_never_lower_than_old_scheme(self):
        for version in self.RELEASED_ASCENDING:
            self.assertGreaterEqual(
                encode_lx_version_code(version),
                old_encode(version),
                version,
            )

    def test_new_builds_are_upgrades_over_r2(self):
        # Installed r2 releases (old encoding) must be upgradeable to r3.
        self.assertGreater(
            encode_lx_version_code("1.15.0-lx.1-rc.13-r3"),
            old_encode("1.15.0-lx.1-rc.13-r2"),
        )
        self.assertGreater(
            encode_lx_version_code("1.14.11-lx.61-r3"),
            old_encode("1.14.11-lx.61-r2"),
        )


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
        self.assertIn('apkAssets.firstOrNull { asset ->\n            supportedAbis.any', text)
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
