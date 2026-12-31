"""SFA application id, versionCode and version metadata patches."""

import pathlib
import re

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


def encode_lx_version_code(version: str) -> int:
    """Deterministic Android versionCode that is monotonic for lx release tags.

    SFA's upstream VERSION_CODE stays constant between lx rc releases, which broke
    update cache invalidation, the in-app update checker and the "update available"
    dialog deduplication. Pack major/minor/patch, lx build number, prerelease
    stage/number and -rN into 31 bits (Android's versionCode limit is 2.1B).

    Bit layout (high to low): major(2) minor(5) patch(4) lx(8) stage(2)
    stage_number(6) revision(4). Revision has 4 bits so auto-bumped -r2..-r15
    releases stay strictly increasing. Earlier layouts used 3 major bits and
    2/3 revision bits; with major=1 the new range starts at 2^29, above the
    entire old major=1 range (below 2^29), so every new build is an upgrade
    over all previously published tags and future builds stay monotonic.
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

    major = max(0, min(major, 3))
    minor = max(0, min(minor, 31))
    patch = max(0, min(patch, 15))
    lx_number = max(0, min(lx_number, 255))
    stage_number = max(0, min(stage_number, 63))
    revision = max(0, min(revision, 15))
    return (
        ((((((major << 5) | minor) << 4) | patch) << 8 | lx_number) << 2 | stage)
        << 6
        | stage_number
    ) << 4 | revision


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
