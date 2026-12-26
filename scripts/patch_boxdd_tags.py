#!/usr/bin/env python3
"""Patch sing-box-lx sources for SFL/SFW builds.

Thin entrypoint; individual patches live in scripts/patches/.
"""

import argparse
import pathlib
import sys

from patches.boxdd_tags import patch_boxdd_tags
from patches.boxdd_tls import patch_boxdd_tls_and_netns
from patches.boxdd_tun import patch_boxdd_tun_and_route
from patches.desktop_linux import patch_desktop_linux_autostart
from patches.desktop_snowfall import patch_desktop_snowfall
from patches.desktop_updates import patch_desktop_updates, patch_windows_update_compare


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("box_dir", type=pathlib.Path, help="Path to sing-box-lx checkout")
    parser.add_argument(
        "--update-repo",
        default=None,
        help="GitHub owner/repo for desktop auto-updater (replaces SagerNet/sing-box)",
    )
    args = parser.parse_args()

    patch_boxdd_tags(args.box_dir)
    patch_boxdd_tun_and_route(args.box_dir)
    patch_boxdd_tls_and_netns(args.box_dir)
    patch_desktop_snowfall(args.box_dir)
    patch_desktop_linux_autostart(args.box_dir)
    patch_windows_update_compare(args.box_dir)
    if args.update_repo:
        patch_desktop_updates(args.box_dir, args.update_repo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
