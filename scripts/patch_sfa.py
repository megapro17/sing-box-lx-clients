#!/usr/bin/env python3
"""Apply minimal sing-box-lx compatibility patches to SagerNet/sing-box-for-android.

Thin entrypoint; individual patches live in scripts/patches/.
"""

import argparse
import json
import pathlib
import sys

from patches.sfa_build import (
    patch_build_gradle,
    patch_file,
    patch_strings_xml,
    patch_version_properties,
)
from patches.sfa_compat import (
    patch_command_client,
    patch_groups_viewmodel,
    patch_setup_options,
)
from patches.sfa_snowfall import patch_snowfall_activity, patch_snowfall_overlay
from patches.sfa_updates import (
    patch_settings_screen,
    patch_update_checker,
    patch_update_dialog,
    patch_update_state,
)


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
            root / "app/src/main/java/io/nekohasekai/sfa/update/UpdateState.kt",
            patch_update_state,
        )
        patch_file(
            root / "app/src/main/java/io/nekohasekai/sfa/compose/component/UpdateDialog.kt",
            patch_update_dialog,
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
