"""Point desktop updater at the fork and compare lx versions correctly."""

import pathlib

DESKTOP_VERSION_COMPARATOR = r'''function splitVersion(version: string): { core: number[]; prerelease: string[] } | null {
  const trimmed = version.trim().replace(/^v/u, "");
  if (trimmed === "") {
    return null;
  }
  const separator = trimmed.indexOf("-");
  const coreText = separator >= 0 ? trimmed.slice(0, separator) : trimmed;
  const prereleaseText = separator >= 0 ? trimmed.slice(separator + 1) : "";
  const core: number[] = [];
  for (const part of coreText.split(".")) {
    if (!/^\d+$/u.test(part)) {
      return null;
    }
    core.push(Number(part));
  }
  const prerelease =
    prereleaseText === ""
      ? []
      : prereleaseText.split(/[.-]/u).filter((token) => token !== "");
  return { core, prerelease };
}

// npm semver treats numeric and alphanumeric prerelease identifiers asymmetrically
// (rc.10-r2 compares greater than rc.11); lx tags need token-by-token ordering.
function compareVersions(left: string, right: string): number {
  const leftParts = splitVersion(left);
  const rightParts = splitVersion(right);
  if (leftParts === null || rightParts === null) {
    return 0;
  }
  const length = Math.max(leftParts.core.length, rightParts.core.length);
  for (let index = 0; index < length; index++) {
    const l = leftParts.core[index] ?? 0;
    const r = rightParts.core[index] ?? 0;
    if (l !== r) {
      return l < r ? -1 : 1;
    }
  }
  const leftPre = leftParts.prerelease;
  const rightPre = rightParts.prerelease;
  if (leftPre.length === 0 && rightPre.length === 0) {
    return 0;
  }
  if (leftPre.length === 0) {
    return 1;
  }
  if (rightPre.length === 0) {
    return -1;
  }
  const common = Math.min(leftPre.length, rightPre.length);
  for (let index = 0; index < common; index++) {
    const l = leftPre[index] ?? "";
    const r = rightPre[index] ?? "";
    const lNumeric = /^\d+$/u.test(l);
    const rNumeric = /^\d+$/u.test(r);
    let result: number;
    if (lNumeric && rNumeric) {
      result = Number(l) - Number(r);
    } else if (lNumeric) {
      result = -1;
    } else if (rNumeric) {
      result = 1;
    } else {
      result = l < r ? -1 : l > r ? 1 : 0;
    }
    if (result !== 0) {
      return result < 0 ? -1 : 1;
    }
  }
  if (leftPre.length === rightPre.length) {
    return 0;
  }
  const longer = leftPre.length > rightPre.length ? leftPre : rightPre;
  const next = longer[common] ?? "";
  if (/^r\d+$/u.test(next)) {
    return leftPre.length > rightPre.length ? 1 : -1;
  }
  return leftPre.length > rightPre.length ? -1 : 1;
}

function shouldIncludeVersion(version: string, track: UpdateTrack): boolean {
  if (splitVersion(version) === null) {
    return false;
  }
  return compareVersions(version, __APP_VERSION__) > 0 || (track === "stable" && APP_IS_PRERELEASE);
}
'''

WINDOWS_UPDATE_VERSION_HELPERS = '''// Patched: badversion.Parse (and libbox.CompareSemver) ignore everything after
// the first "-lx.N" component, so rc.12 and rc.13 look equal on Windows.
func compareUpdateVersions(left string, right string) int {
	leftCore, leftPre := splitUpdateVersion(left)
	rightCore, rightPre := splitUpdateVersion(right)
	for index := 0; index < len(leftCore) || index < len(rightCore); index++ {
		var leftValue, rightValue int
		if index < len(leftCore) {
			leftValue = leftCore[index]
		}
		if index < len(rightCore) {
			rightValue = rightCore[index]
		}
		if leftValue != rightValue {
			if leftValue < rightValue {
				return -1
			}
			return 1
		}
	}
	if len(leftPre) == 0 && len(rightPre) == 0 {
		return 0
	}
	if len(leftPre) == 0 {
		return 1
	}
	if len(rightPre) == 0 {
		return -1
	}
	common := len(leftPre)
	if len(rightPre) < common {
		common = len(rightPre)
	}
	for index := 0; index < common; index++ {
		leftToken := leftPre[index]
		rightToken := rightPre[index]
		leftNumber, leftErr := strconv.ParseInt(leftToken, 10, 64)
		rightNumber, rightErr := strconv.ParseInt(rightToken, 10, 64)
		switch {
		case leftErr == nil && rightErr == nil:
			if leftNumber != rightNumber {
				if leftNumber < rightNumber {
					return -1
				}
				return 1
			}
		case leftErr == nil:
			return -1
		case rightErr == nil:
			return 1
		default:
			if leftToken != rightToken {
				if leftToken < rightToken {
					return -1
				}
				return 1
			}
		}
	}
	if len(leftPre) == len(rightPre) {
		return 0
	}
	longer := leftPre
	if len(rightPre) > len(leftPre) {
		longer = rightPre
	}
	next := longer[common]
	isRevision := len(next) > 1 && next[0] == 'r'
	if isRevision {
		for _, character := range next[1:] {
			if character < '0' || character > '9' {
				isRevision = false
				break
			}
		}
	}
	if isRevision {
		if len(leftPre) > len(rightPre) {
			return 1
		}
		return -1
	}
	if len(leftPre) > len(rightPre) {
		return -1
	}
	return 1
}

func splitUpdateVersion(version string) ([]int, []string) {
	trimmed := strings.TrimSpace(version)
	trimmed = strings.TrimPrefix(trimmed, "v")
	coreText := trimmed
	prereleaseText := ""
	if separator := strings.IndexByte(trimmed, '-'); separator >= 0 {
		coreText = trimmed[:separator]
		prereleaseText = trimmed[separator+1:]
	}
	core := make([]int, 0, 3)
	for _, part := range strings.Split(coreText, ".") {
		value, _ := strconv.Atoi(part)
		core = append(core, value)
	}
	var prerelease []string
	if prereleaseText != "" {
		prerelease = strings.FieldsFunc(prereleaseText, func(character rune) bool {
			return character == '.' || character == '-'
		})
	}
	return core, prerelease
}

'''


def patch_desktop_updates(box_dir: pathlib.Path, update_repo: str) -> None:
    updates_ts = box_dir / "clients/desktop/src/main/updates.ts"
    if not updates_ts.is_file():
        raise FileNotFoundError(f"Expected file not found: {updates_ts}")
    text = updates_ts.read_text(encoding="utf-8")
    changed = False

    old_url = "https://api.github.com/repos/SagerNet/sing-box/releases"
    new_url = f"https://api.github.com/repos/{update_repo}/releases"
    if new_url not in text:
        if old_url not in text:
            raise RuntimeError(f"Could not find RELEASES_URL in {updates_ts}")
        text = text.replace(old_url, new_url, 1)
        changed = True

    if "?per_page=3" in text:
        # A three-release window can miss the newest prerelease when stable and
        # beta builds share a created_at timestamp; fetch the full release page.
        text = text.replace("?per_page=3", "?per_page=100", 1)
        changed = True

    if "function compareVersions(" not in text:
        old_import = 'import { compare, gt, prerelease, valid } from "semver";'
        new_import = 'import { prerelease } from "semver";'
        old_should = (
            "function shouldIncludeVersion(version: string, track: UpdateTrack): boolean {\n"
            "  const normalizedVersion = valid(version);\n"
            "  if (normalizedVersion === null) {\n"
            "    return false;\n"
            "  }\n"
            "  return gt(normalizedVersion, __APP_VERSION__) || (track === \"stable\" && APP_IS_PRERELEASE);\n"
            "}\n"
        )
        old_select = "if (best !== null && compare(version, best.versionName) <= 0) {"
        new_select = "if (best !== null && compareVersions(version, best.versionName) <= 0) {"
        if old_import not in text or old_should not in text or old_select not in text:
            raise RuntimeError(f"Could not find update version comparison in {updates_ts}")
        text = text.replace(old_import, new_import, 1)
        text = text.replace(old_should, DESKTOP_VERSION_COMPARATOR, 1)
        text = text.replace(old_select, new_select, 1)
        changed = True

    if changed:
        updates_ts.write_text(text, encoding="utf-8")
        print(f"[patched] {updates_ts} (RELEASES_URL -> {update_repo}, lx version ordering)")
    else:
        print(f"[unchanged] {updates_ts}")


def patch_windows_update_compare(box_dir: pathlib.Path) -> None:
    candidates = [
        (
            box_dir / "experimental/desktop/update_windows.go",
            "\tif !badversion.IsValid(C.Version) || !badversion.Parse(installerIdentity.version).GreaterThan(badversion.Parse(C.Version)) {\n"
            "\t\treturn UpdateNotNewer, nil\n"
            "\t}\n",
            "\tif !badversion.IsValid(C.Version) || compareUpdateVersions(installerIdentity.version, C.Version) <= 0 {\n"
            "\t\treturn UpdateNotNewer, nil\n"
            "\t}\n",
            False,
        ),
        (
            box_dir / "experimental/boxdd/update_windows.go",
            "\tif !libbox.CompareSemver(installerIdentity.version, C.Version) {\n",
            "\tif compareUpdateVersions(installerIdentity.version, C.Version) <= 0 {\n",
            True,
        ),
    ]
    for path, old_condition, new_condition, drop_libbox_import in candidates:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        changed = False
        if new_condition not in text:
            if old_condition not in text:
                print(f"[skipped] {path} (update version comparison: block not present)")
                continue
            text = text.replace(old_condition, new_condition, 1)
            changed = True
        if drop_libbox_import and '\t"github.com/sagernet/sing-box/experimental/libbox"\n' in text:
            text = text.replace('\t"github.com/sagernet/sing-box/experimental/libbox"\n', "", 1)
            changed = True
        if '\t"strconv"\n' not in text:
            old_import = '\t"path/filepath"\n\t"strings"\n'
            new_import = '\t"path/filepath"\n\t"strconv"\n\t"strings"\n'
            if old_import not in text:
                print(f"[skipped] {path} (strconv import: block not present)")
                continue
            text = text.replace(old_import, new_import, 1)
            changed = True
        if "func compareUpdateVersions(" not in text:
            anchor = "func launchUpdateInstaller(installerPath string, sessionID uint32) (windows.Handle, error) {"
            if anchor not in text:
                print(f"[skipped] {path} (update version helper: anchor not present)")
                continue
            text = text.replace(anchor, WINDOWS_UPDATE_VERSION_HELPERS + anchor, 1)
            changed = True
        if changed:
            path.write_text(text, encoding="utf-8")
            print(f"[patched] {path} (lx-aware update version comparison)")
        else:
            print(f"[unchanged] {path} (lx-aware update version comparison)")
