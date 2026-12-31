#!/usr/bin/env python3
"""Generate concise GitHub Release notes from the upstream sing-box-lx release.

Only the useful changelog is copied from Leadaxe/sing-box-lx: the huge download
table (links to upstream binaries, not our client packages), <details> blocks
and upstream sing-box release bodies are not pasted into the SFA update dialog.
Build details come from workflow outputs instead of a stale static template.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

MAX_BODY = 20000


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


def extract_changelog(body: str) -> str:
    """Extract the human changelog section from an upstream sing-box-lx body.

    1.15 rc bodies have "### What's new in this release" followed by the
    changelog, then a downloads/details footer. 1.14 bodies put the full
    changelog inside a <details><summary><h2>🇷🇺 Русский</h2> block. Fallback:
    drop tables, details blocks and footer links so a future format change
    still produces something readable.
    """
    text = (body or "").strip()
    if not text:
        return ""

    heading = re.search(r"(?m)^#{2,4}\s+What['’]s new in this release\s*$", text)
    if heading:
        rest = text[heading.end():]
        cut = re.search(
            r"(?m)^(?:---\s*$|<details|Config reference:|## Build details)",
            rest,
        )
        section = rest[: cut.start()] if cut else rest
        section = section.strip(" \n-")
        if section:
            return trim(section)

    for lang in ("Русский", "English"):
        pattern = re.compile(
            r"<details[^>]*>\s*<summary>\s*<h2>[^<]*"
            + lang
            + r"[^<]*</h2>\s*</summary>(.*?)</details>",
            re.S | re.I,
        )
        match = pattern.search(text)
        if match:
            section = match.group(1).strip()
            if section:
                return trim(section)

    lines: list[str] = []
    in_details = False
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("<details"):
            in_details = True
            continue
        if in_details:
            if stripped.startswith("</details>"):
                in_details = False
            continue
        if line.startswith("|") or line.startswith("Previous release"):
            continue
        lines.append(line)
    return trim("\n".join(lines).strip())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lx-tag", required=True, help="Built Leadaxe/sing-box-lx tag")
    parser.add_argument("--sfa-ref", default="", help="Resolved SagerNet/sing-box-for-android ref")
    parser.add_argument("--go-version", default="", help="Go version used for the build")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    lx_tag = args.lx_tag.strip()
    lx = release(lx_tag, "Leadaxe/sing-box-lx")
    lx_body = (lx or {}).get("body", "") or ""
    base_match = re.search(r"base\s+\*\*(v[0-9][^*\s]*)", lx_body)
    base_tag = base_match.group(1) if base_match else ""
    changelog = extract_changelog(lx_body)

    base_line = f", base `{base_tag}`" if base_tag else ""
    parts = [
        f"Official SagerNet GUI clients built from source on top of "
        f"[`Leadaxe/sing-box-lx`](https://github.com/Leadaxe/sing-box-lx/releases/tag/{lx_tag}) "
        f"(`{lx_tag}`{base_line}).",
        "",
    ]

    if changelog:
        parts += [f"## What's new in sing-box-lx `{lx_tag}`", "", changelog, ""]
    else:
        parts += [
            f"## What's new in sing-box-lx `{lx_tag}`",
            "",
            f"See the upstream release notes: https://github.com/Leadaxe/sing-box-lx/releases/tag/{lx_tag}",
            "",
        ]

    details = [
        "## Build details",
        f"- **Upstream:** `Leadaxe/sing-box-lx` [`{lx_tag}`](https://github.com/Leadaxe/sing-box-lx/releases/tag/{lx_tag})",
    ]
    if base_tag:
        details.append(
            f"- **Base:** `SagerNet/sing-box` [`{base_tag}`](https://github.com/SagerNet/sing-box/releases/tag/{base_tag})"
        )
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
