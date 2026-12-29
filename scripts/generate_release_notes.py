#!/usr/bin/env python3
"""Generate GitHub Release notes from the upstream sing-box-lx release.

The release body is taken from Leadaxe/sing-box-lx for the exact lx tag we
built, plus the matching SagerNet/sing-box upstream release notes when the
base version can be parsed. Build details come from workflow outputs instead
of a stale static template.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

MAX_BODY = 90000


def gh_api(endpoint: str):
    """Fetch a GitHub API endpoint with the gh CLI (uses GH_TOKEN in CI)."""
    proc = subprocess.run(
        ["gh", "api", endpoint],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"gh api {endpoint} failed")
    return json.loads(proc.stdout)


def release(tag: str, repo: str):
    try:
        return gh_api(f"repos/{repo}/releases/tags/{tag}")
    except Exception as exc:  # noqa: BLE001 - upstream notes must not fail the release
        print(f"warning: could not fetch {repo}@{tag}: {exc}", file=sys.stderr)
        return None


def trim(text: str) -> str:
    text = (text or "").strip()
    if len(text) <= MAX_BODY:
        return text
    return text[:MAX_BODY].rstrip() + "\n\n… *(truncated; see upstream release for full notes)*"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lx-tag", required=True, help="Built Leadaxe/sing-box-lx tag")
    parser.add_argument("--sfa-ref", default="", help="Resolved SagerNet/sing-box-for-android ref")
    parser.add_argument("--go-version", default="", help="Go version used for the build")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    lx_tag = args.lx_tag.strip()
    lx = release(lx_tag, "Leadaxe/sing-box-lx")
    lx_body = trim((lx or {}).get("body", ""))

    base_match = re.search(r"base\s+\*\*(v[0-9][^*\s]*)", lx_body)
    base_tag = base_match.group(1) if base_match else ""
    base_body = ""
    if base_tag:
        base = release(base_tag, "SagerNet/sing-box")
        base_body = trim((base or {}).get("body", ""))

    base_line = f", base `{base_tag}`" if base_tag else ""
    parts = [
        f"Official SagerNet GUI clients built from source on top of "
        f"[`Leadaxe/sing-box-lx`](https://github.com/Leadaxe/sing-box-lx/releases/tag/{lx_tag}) "
        f"(`{lx_tag}`{base_line}).",
        "",
    ]

    if lx_body:
        parts += [f"## What's new in sing-box-lx `{lx_tag}`", "", lx_body, ""]
    else:
        parts += [
            f"## What's new in sing-box-lx `{lx_tag}`",
            "",
            f"See the upstream release notes: https://github.com/Leadaxe/sing-box-lx/releases/tag/{lx_tag}",
            "",
        ]

    if base_body:
        parts += [
            "<details>",
            f"<summary>Upstream sing-box <code>{base_tag}</code> release notes</summary>",
            "",
            base_body,
            "",
            "</details>",
            "",
        ]

    details = [
        "## Build details",
        f"- **Upstream:** `Leadaxe/sing-box-lx` `{lx_tag}`",
    ]
    if base_tag:
        details.append(f"- **Base:** `SagerNet/sing-box` `{base_tag}`")
    if args.sfa_ref:
        details.append(f"- **SFA ref:** `{args.sfa_ref}`")
    if args.go_version:
        details.append(f"- **Go:** `{args.go_version}`")
    details += [
        "- **Artifacts:** Android SFA APKs (universal + ABIs), Linux SFL `.deb`/`.rpm`/`.pkg.tar.zst`, Windows SFW `.exe` — see assets and `SHA256SUMS.txt`.",
    ]
    parts += details

    args.output.write_text("\n".join(parts).rstrip() + "\n", encoding="utf-8")
    print(f"wrote {args.output} ({args.output.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
