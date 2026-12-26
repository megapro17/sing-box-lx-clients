#!/usr/bin/env python3
"""Enable pure-Go sing-box-lx protocol tags (xhttp, awg, trusttunnel, chain, impair)
in build_boxdd without enabling with_lx_command (so SFL/SFW keep full config-ordered
group lists), and make shared configs tolerant of platform-only options on non-Linux."""

import argparse
import pathlib
import re
import sys

EXTRA_TAGS = [
    "with_xhttp",
    "with_awg",
    "with_trusttunnel",
    "with_lx_chain",
    "with_lx_impair",
]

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


def patch_text(path: pathlib.Path, label: str, old: str, new: str, required: bool = True) -> None:
    if not path.is_file():
        if not required:
            print(f"[skipped] {path} ({label}: file not present in this version)")
            return
        raise FileNotFoundError(f"Expected file not found: {path}")
    text = path.read_text(encoding="utf-8")
    if new in text:
        print(f"[unchanged] {path} ({label})")
        return
    if old not in text:
        if not required:
            print(f"[skipped] {path} ({label}: block not present in this version)")
            return
        raise RuntimeError(f"Could not find {label} block in {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print(f"[patched] {path} ({label})")


def patch_desktop_snowfall(box_dir: pathlib.Path) -> None:
    source = pathlib.Path(__file__).resolve().parent / "overlays" / "SnowfallOverlay.tsx"
    if not source.is_file():
        raise FileNotFoundError(f"Expected overlay source not found: {source}")
    renderer = box_dir / "clients/desktop/src/renderer/src"
    main_tsx = renderer / "main.tsx"
    if not main_tsx.is_file():
        raise FileNotFoundError(f"Expected file not found: {main_tsx}")
    target = renderer / "SnowfallOverlay.tsx"
    content = source.read_text(encoding="utf-8")
    if target.is_file() and target.read_text(encoding="utf-8") == content:
        print(f"[unchanged] {target}")
    else:
        target.write_text(content, encoding="utf-8")
        print(f"[patched] {target} (new-year snowfall overlay)")

    text = main_tsx.read_text(encoding="utf-8")
    import_marker = 'import { createDesktopHost } from "./host";'
    if 'from "./SnowfallOverlay"' not in text:
        if import_marker not in text:
            raise RuntimeError(f"Could not find host import in {main_tsx}")
        text = text.replace(
            import_marker,
            import_marker + '\nimport { SnowfallOverlay } from "./SnowfallOverlay";',
            1,
        )
    if "<SnowfallOverlay />" not in text:
        old_render = (
            "  <StrictMode>\n"
            "    <App desktop={desktop} />\n"
            "  </StrictMode>,\n"
        )
        new_render = (
            "  <StrictMode>\n"
            "    <>\n"
            "      <App desktop={desktop} />\n"
            "      <SnowfallOverlay />\n"
            "    </>\n"
            "  </StrictMode>,\n"
        )
        if old_render not in text:
            raise RuntimeError(f"Could not find App render block in {main_tsx}")
        text = text.replace(old_render, new_render, 1)
    original = main_tsx.read_text(encoding="utf-8")
    if text == original:
        print(f"[unchanged] {main_tsx}")
    else:
        main_tsx.write_text(text, encoding="utf-8")
        print(f"[patched] {main_tsx} (snowfall overlay render)")


def patch_desktop_linux_autostart(box_dir: pathlib.Path) -> None:
    """Fix the "Start at login" checkbox on Linux wayland sessions.

    1. The generated ~/.config/autostart/sing-box.desktop entry lacked an explicit
       --ozone-platform=wayland argument. Electron then picked native Wayland and
       the app relaunched itself under XWayland detached with ignored stdio, which
       broke tray initialization at login (invisible GUI, no tray icon).
    2. Electron's SNI tray icon was created before plasmashell registered
       org.kde.StatusNotifierWatcher, so the icon could be lost at login. Wait for
       the StatusNotifier host before creating the tray.
    """
    login_item = box_dir / "clients/desktop/src/main/loginItem.ts"
    if login_item.is_file():
        text = login_item.read_text(encoding="utf-8")
        if "function linuxLoginItemExec()" in text:
            print(f"[unchanged] {login_item} (linux autostart exec)")
        else:
            old_helper_anchor = (
                "function setLinuxOpenAtLogin(value: boolean) {\n"
            )
            new_helper = (
                "function linuxLoginItemExec(): string {\n"
                "  const arguments_: string[] = [\n"
                "    escapeDesktopExecArgument(app.getPath(\"exe\")),\n"
                "    LOGIN_ITEM_ARGUMENT,\n"
                "  ];\n"
                "  // Patched: pass the Wayland platform explicitly. Otherwise Electron picks\n"
                "  // native Wayland and the app relaunches itself under XWayland detached\n"
                "  // with ignored stdio, so the login-start tray can silently fail.\n"
                "  if (\n"
                "    process.env.XDG_SESSION_TYPE?.toLowerCase() === \"wayland\" ||\n"
                "    (process.env.WAYLAND_DISPLAY !== undefined && process.env.WAYLAND_DISPLAY !== \"\")\n"
                "  ) {\n"
                "    arguments_.push(\"--ozone-platform=wayland\");\n"
                "  }\n"
                "  return arguments_.join(\" \");\n"
                "}\n"
                "\n"
                "function setLinuxOpenAtLogin(value: boolean) {\n"
            )
            old_exec_line = "      `Exec=${escapeDesktopExecArgument(app.getPath(\"exe\"))} ${LOGIN_ITEM_ARGUMENT}`,\n"
            new_exec_line = "      `Exec=${linuxLoginItemExec()}`,\n"
            if old_helper_anchor not in text or old_exec_line not in text:
                print(
                    f"[skipped] {login_item} (linux autostart exec: block not present in this version)"
                )
            else:
                text = text.replace(old_helper_anchor, new_helper, 1)
                text = text.replace(old_exec_line, new_exec_line, 1)
                login_item.write_text(text, encoding="utf-8")
                print(f"[patched] {login_item} (wayland autostart exec)")
    else:
        print(f"[skipped] {login_item} (linux autostart exec: file not present in this version)")

    tray_ts = box_dir / "clients/desktop/src/main/tray.ts"
    if tray_ts.is_file():
        text = tray_ts.read_text(encoding="utf-8")
        if "function createTrayWhenReady" in text:
            print(f"[unchanged] {tray_ts} (tray host wait)")
        else:
            old_import = 'import { X11Tray } from "./x11Tray";\n'
            new_import = (
                old_import
                + 'import * as dbus from "dbus-next";\n'
                + 'import { trayEnabled } from "./settings";\n'
            )
            old_head = (
                "export function updateTrayVisibility(enabled: boolean) {\n"
                "  if (!enabled) {\n"
                "    tray?.destroy();\n"
                "    tray = null;\n"
                "    x11Tray?.destroy();\n"
                "    x11Tray = null;\n"
                "    destroyTrayMenuWindow();\n"
                "    return;\n"
                "  }\n"
                "  if (tray !== null || x11Tray !== null) {\n"
                "    return;\n"
                "  }\n"
                "  // Electron resolves the ozone platform before the main script runs and\n"
                "  // appends the result to its command line, so the switch value reports the\n"
                "  // platform actually in use even when nothing was passed.\n"
                "  if (process.platform !== \"linux\" || app.commandLine.getSwitchValue(\"ozone-platform\") !== \"x11\") {\n"
                "    createElectronTray();\n"
                "    return;\n"
                "  }\n"
                "  prepareTrayMenuWindow(cursorAnchor());\n"
            )
            new_head = (
                "function createTray() {\n"
                "  // Electron resolves the ozone platform before the main script runs and\n"
                "  // appends the result to its command line, so the switch value reports the\n"
                "  // platform actually in use even when nothing was passed.\n"
                "  if (process.platform !== \"linux\" || app.commandLine.getSwitchValue(\"ozone-platform\") !== \"x11\") {\n"
                "    createElectronTray();\n"
                "    return;\n"
                "  }\n"
                "  prepareTrayMenuWindow(cursorAnchor());\n"
            )
            old_tail = (
                "    console.error(\"failed to initialize X11 tray:\", error);\n"
                "    currentTray.destroy();\n"
                "    x11Tray = null;\n"
                "    destroyTrayMenuWindow();\n"
                "    createElectronTray();\n"
                "  });\n"
                "}\n"
            )
            new_tail = old_tail + (
                "\n"
                "interface DBusDaemonInterface extends dbus.ClientInterface {\n"
                "  NameHasOwner(name: string): Promise<boolean>;\n"
                "}\n"
                "\n"
                "const TRAY_HOST_RETRY_INTERVAL_MILLISECONDS = 500;\n"
                "const TRAY_HOST_RETRY_ATTEMPTS = 60;\n"
                "let trayCreationPending = false;\n"
                "\n"
                "function hasStatusNotifierWatcher(): Promise<boolean> {\n"
                "  return new Promise((resolve) => {\n"
                "    let bus: ReturnType<typeof dbus.sessionBus>;\n"
                "    try {\n"
                "      bus = dbus.sessionBus();\n"
                "    } catch {\n"
                "      resolve(false);\n"
                "      return;\n"
                "    }\n"
                "    const finish = (result: boolean) => {\n"
                "      try {\n"
                "        bus.disconnect();\n"
                "      } catch {\n"
                "        // ignore\n"
                "      }\n"
                "      resolve(result);\n"
                "    };\n"
                "    void bus\n"
                "      .getProxyObject(\"org.freedesktop.DBus\", \"/org/freedesktop/DBus\")\n"
                "      .then(async (object) => {\n"
                "        const iface = object.getInterface(\"org.freedesktop.DBus\") as DBusDaemonInterface;\n"
                "        for (const name of [\n"
                "          \"org.kde.StatusNotifierWatcher\",\n"
                "          \"org.ayatana.kde.StatusNotifierWatcher\",\n"
                "        ]) {\n"
                "          if (await iface.NameHasOwner(name)) {\n"
                "            return true;\n"
                "          }\n"
                "        }\n"
                "        return false;\n"
                "      })\n"
                "      .then(finish, () => finish(false));\n"
                "  });\n"
                "}\n"
                "\n"
                "function createTrayWhenReady() {\n"
                "  if (trayCreationPending) {\n"
                "    return;\n"
                "  }\n"
                "  trayCreationPending = true;\n"
                "  let attempts = TRAY_HOST_RETRY_ATTEMPTS;\n"
                "  const attempt = () => {\n"
                "    void hasStatusNotifierWatcher().then((ready) => {\n"
                "      if (tray !== null || x11Tray !== null || !trayEnabled()) {\n"
                "        trayCreationPending = false;\n"
                "        return;\n"
                "      }\n"
                "      if (!ready && --attempts > 0) {\n"
                "        setTimeout(attempt, TRAY_HOST_RETRY_INTERVAL_MILLISECONDS);\n"
                "        return;\n"
                "      }\n"
                "      trayCreationPending = false;\n"
                "      createTray();\n"
                "    });\n"
                "  };\n"
                "  attempt();\n"
                "}\n"
                "\n"
                "export function updateTrayVisibility(enabled: boolean) {\n"
                "  if (!enabled) {\n"
                "    trayCreationPending = false;\n"
                "    tray?.destroy();\n"
                "    tray = null;\n"
                "    x11Tray?.destroy();\n"
                "    x11Tray = null;\n"
                "    destroyTrayMenuWindow();\n"
                "    return;\n"
                "  }\n"
                "  if (tray !== null || x11Tray !== null) {\n"
                "    return;\n"
                "  }\n"
                "  if (process.platform !== \"linux\") {\n"
                "    createTray();\n"
                "    return;\n"
                "  }\n"
                "  createTrayWhenReady();\n"
                "}\n"
            )
            if (
                old_import not in text
                or old_head not in text
                or old_tail not in text
            ):
                print(f"[skipped] {tray_ts} (tray host wait: block not present in this version)")
            else:
                text = text.replace(old_import, new_import, 1)
                text = text.replace(old_head, new_head, 1)
                text = text.replace(old_tail, new_tail, 1)
                tray_ts.write_text(text, encoding="utf-8")
                print(f"[patched] {tray_ts} (tray host wait)")
    else:
        print(f"[skipped] {tray_ts} (tray host wait: file not present in this version)")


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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("box_dir", type=pathlib.Path, help="Path to sing-box-lx checkout")
    parser.add_argument(
        "--update-repo",
        default=None,
        help="GitHub owner/repo for desktop auto-updater (replaces SagerNet/sing-box)",
    )
    args = parser.parse_args()

    target = args.box_dir / "cmd/internal/build_boxdd/main.go"
    if not target.is_file():
        raise FileNotFoundError(f"Expected file not found: {target}")

    text = target.read_text(encoding="utf-8")
    marker = 'tags := strings.Split(strings.TrimSpace(string(content)), ",")'
    if marker not in text:
        raise RuntimeError(f"Could not find buildTags marker in {target}")

    if all(f'"{tag}"' in text for tag in EXTRA_TAGS):
        print(f"[unchanged] {target}")
    else:
        # Drop an append line injected by an older version of this patcher, if any.
        pattern = re.compile(re.escape(marker) + r'\n\ttags = append\(tags, [^\n]*\)')
        text = pattern.sub(marker, text, count=1)
        if marker not in text:
            raise RuntimeError(f"Could not find buildTags marker in {target}")
        tags_literal = ", ".join(f'"{t}"' for t in EXTRA_TAGS)
        replacement = f"{marker}\n\ttags = append(tags, {tags_literal})"
        target.write_text(text.replace(marker, replacement, 1), encoding="utf-8")
        print(f"[patched] {target} (+{', '.join(EXTRA_TAGS)})")

    # Ignore tun.auto_redirect on non-Linux platforms (so one config works on Linux/Android/Windows)
    tun_inbound = args.box_dir / "protocol/tun/inbound.go"
    if not tun_inbound.is_file():
        raise FileNotFoundError(f"Expected file not found: {tun_inbound}")
    tun_text = tun_inbound.read_text(encoding="utf-8")
    old_block = (
        '\tif options.AutoRedirect {\n'
        '\t\tif !options.AutoRoute {\n'
        '\t\t\treturn nil, E.New("`auto_route` is required by `auto_redirect`")\n'
        '\t\t}\n'
        '\t\tif !C.IsLinux {'
    )
    new_block = (
        '\tif options.AutoRedirect && C.IsLinux {\n'
        '\t\tif !options.AutoRoute {\n'
        '\t\t\treturn nil, E.New("`auto_route` is required by `auto_redirect`")\n'
        '\t\t}\n'
        '\t\tif !C.IsLinux {'
    )
    if "if options.AutoRedirect && C.IsLinux {" in tun_text:
        print(f"[unchanged] {tun_inbound} (auto_redirect)")
    elif old_block in tun_text:
        tun_inbound.write_text(tun_text.replace(old_block, new_block, 1), encoding="utf-8")
        print(f"[patched] {tun_inbound} (ignore auto_redirect on non-Linux)")
    else:
        print(f"[skipped] {tun_inbound} (auto_redirect: block not present in this version)")

    # Ignore tun.multi_queue on non-Linux / platform-interface platforms
    mq_old = (
        '\tif options.MultiQueue {\n'
        '\t\tif !C.IsLinux || usePlatformInterface {\n'
        '\t\t\treturn nil, E.New("`multi_queue` is only supported on Linux")\n'
        '\t\t}'
    )
    mq_new = (
        '\tif options.MultiQueue && C.IsLinux && !usePlatformInterface {\n'
        '\t\tif !C.IsLinux || usePlatformInterface {\n'
        '\t\t\treturn nil, E.New("`multi_queue` is only supported on Linux")\n'
        '\t\t}'
    )
    tun_text = tun_inbound.read_text(encoding="utf-8")
    if "if options.MultiQueue && C.IsLinux && !usePlatformInterface {" in tun_text:
        print(f"[unchanged] {tun_inbound} (multi_queue)")
    elif mq_old in tun_text:
        tun_inbound.write_text(tun_text.replace(mq_old, mq_new, 1), encoding="utf-8")
        print(f"[patched] {tun_inbound} (ignore multi_queue on non-Linux)")
    else:
        print(f"[skipped] {tun_inbound} (multi_queue: not present in this version)")

    # Ignore Linux-only tun.netns on other platforms instead of failing startup.
    patch_text(
        tun_inbound,
        "netns on non-Linux",
        '\tif options.NetNs != "" && !C.IsLinux {\n'
        '\t\treturn nil, E.New("`netns` is only supported on Linux")\n'
        '\t}\n',
        '\tif options.NetNs != "" && !C.IsLinux {\n'
        '\t\t// Patched: ignore netns on non-Linux instead of failing startup\n'
        '\t\toptions.NetNs = ""\n'
        '\t}\n',
        required=False,
    )

    # Ignore Linux-only route.default_mark on other platforms.
    patch_text(
        args.box_dir / "route/network.go",
        "default_mark on non-Linux",
        '\t} else if options.DefaultMark != 0 && !C.IsLinux {\n'
        '\t\treturn nil, E.New("`default_mark` is only supported on linux")\n'
        '\t}\n',
        '\t} else if options.DefaultMark != 0 && !C.IsLinux {\n'
        '\t\t// Patched: ignore default_mark on non-Linux instead of failing startup\n'
        '\t\toptions.DefaultMark = 0\n'
        '\t}\n',
        required=False,
    )

    # Ignore Linux-only outbound dial options on other platforms.
    dialer_default = args.box_dir / "common/dialer/default.go"
    patch_text(
        dialer_default,
        "routing_mark on non-Linux",
        '\tif options.RoutingMark > 0 {\n'
        '\t\tif !C.IsLinux {\n'
        '\t\t\treturn nil, E.New("`routing_mark` is only supported on Linux")\n'
        '\t\t}\n'
        '\t\tdialer.Control = control.Append(dialer.Control, setMarkWrapper(networkManager, uint32(options.RoutingMark), false))\n'
        '\t\tlistenConfig.Control = control.Append(listenConfig.Control, setMarkWrapper(networkManager, uint32(options.RoutingMark), false))\n'
        '\t}\n',
        '\tif options.RoutingMark > 0 && C.IsLinux {\n'
        '\t\tdialer.Control = control.Append(dialer.Control, setMarkWrapper(networkManager, uint32(options.RoutingMark), false))\n'
        '\t\tlistenConfig.Control = control.Append(listenConfig.Control, setMarkWrapper(networkManager, uint32(options.RoutingMark), false))\n'
        '\t}\n',
        required=False,
    )
    patch_text(
        dialer_default,
        "bind_address_no_port on non-Linux",
        '\tif options.BindAddressNoPort {\n'
        '\t\tif !C.IsLinux {\n'
        '\t\t\treturn nil, E.New("`bind_address_no_port` is only supported on Linux")\n'
        '\t\t}\n'
        '\t\tdialer.Control = control.Append(dialer.Control, control.BindAddressNoPort())\n'
        '\t}\n',
        '\tif options.BindAddressNoPort && C.IsLinux {\n'
        '\t\tdialer.Control = control.Append(dialer.Control, control.BindAddressNoPort())\n'
        '\t}\n',
        required=False,
    )

    # Ignore tls_spoof on platforms where raw spoofing is unavailable (e.g. Windows arm64).
    patch_text(
        args.box_dir / "common/tlsspoof/spoof.go",
        "tls_spoof on unsupported platform",
        '\tif !PlatformSupported {\n'
        '\t\treturn "", 0, E.New("tls_spoof is not supported on this platform")\n'
        '\t}\n',
        '\tif !PlatformSupported {\n'
        '\t\t// Patched: ignore tls_spoof on unsupported platforms instead of failing startup\n'
        '\t\treturn "", 0, nil\n'
        '\t}\n',
        required=False,
    )

    # Ignore Linux-only kTLS on other platforms instead of failing startup.
    ktls_patches = [
        (
            "common/tls/std_client.go",
            "kTLS client (std)",
            '\tif options.KernelRx || options.KernelTx {\n'
            '\t\tif !C.IsLinux {\n'
            '\t\t\treturn nil, E.New("kTLS is only supported on Linux")\n'
            '\t\t}\n'
            '\t\tconfig = &KTLSClientConfig{\n',
            '\t// Patched: ignore kTLS on non-Linux instead of failing startup\n'
            '\tif (options.KernelRx || options.KernelTx) && C.IsLinux {\n'
            '\t\tconfig = &KTLSClientConfig{\n',
        ),
        (
            "common/tls/utls_client.go",
            "kTLS client (utls)",
            '\tif (options.KernelRx || options.KernelTx) && !common.PtrValueOrDefault(options.Reality).Enabled {\n'
            '\t\tif !C.IsLinux {\n'
            '\t\t\treturn nil, E.New("kTLS is only supported on Linux")\n'
            '\t\t}\n'
            '\t\tconfig = &KTLSClientConfig{\n',
            '\t// Patched: ignore kTLS on non-Linux instead of failing startup\n'
            '\tif (options.KernelRx || options.KernelTx) && !common.PtrValueOrDefault(options.Reality).Enabled && C.IsLinux {\n'
            '\t\tconfig = &KTLSClientConfig{\n',
        ),
        (
            "common/tls/reality_client.go",
            "kTLS client (reality)",
            '\tif options.KernelRx || options.KernelTx {\n'
            '\t\tif !C.IsLinux {\n'
            '\t\t\treturn nil, E.New("kTLS is only supported on Linux")\n'
            '\t\t}\n'
            '\t\tconfig = &KTLSClientConfig{\n',
            '\t// Patched: ignore kTLS on non-Linux instead of failing startup\n'
            '\tif (options.KernelRx || options.KernelTx) && C.IsLinux {\n'
            '\t\tconfig = &KTLSClientConfig{\n',
        ),
        (
            "common/tls/std_server.go",
            "kTLS server (std)",
            '\tif options.KernelTx || options.KernelRx {\n'
            '\t\tif !C.IsLinux {\n'
            '\t\t\treturn nil, E.New("kTLS is only supported on Linux")\n'
            '\t\t}\n'
            '\t\tconfig = &KTlSServerConfig{\n',
            '\t// Patched: ignore kTLS on non-Linux instead of failing startup\n'
            '\tif (options.KernelTx || options.KernelRx) && C.IsLinux {\n'
            '\t\tconfig = &KTlSServerConfig{\n',
        ),
        (
            "common/tls/reality_server.go",
            "kTLS server (reality)",
            '\tif options.KernelTx || options.KernelRx {\n'
            '\t\tif !C.IsLinux {\n'
            '\t\t\treturn nil, E.New("kTLS is only supported on Linux")\n'
            '\t\t}\n'
            '\t\tconfig = &KTlSServerConfig{\n',
            '\t// Patched: ignore kTLS on non-Linux instead of failing startup\n'
            '\tif (options.KernelTx || options.KernelRx) && C.IsLinux {\n'
            '\t\tconfig = &KTlSServerConfig{\n',
        ),
    ]
    for rel_path, label, old, new in ktls_patches:
        patch_text(args.box_dir / rel_path, label, old, new, required=False)

    # Ignore network_namespaces on non-Linux instead of failing startup (stub manager).
    netns_stub = args.box_dir / "common/netns/manager_stub.go"
    patch_text(
        netns_stub,
        "network_namespaces import cleanup",
        'import (\n'
        '\t"github.com/sagernet/sing-box/adapter"\n'
        '\t"github.com/sagernet/sing-box/option"\n'
        '\tE "github.com/sagernet/sing/common/exceptions"\n'
        '\t"github.com/sagernet/sing/common/logger"\n'
        ')\n',
        'import (\n'
        '\t"github.com/sagernet/sing-box/adapter"\n'
        '\t"github.com/sagernet/sing-box/option"\n'
        '\t"github.com/sagernet/sing/common/logger"\n'
        ')\n',
        required=False,
    )
    patch_text(
        netns_stub,
        "network_namespaces on non-Linux",
        '\tif len(namespaces) > 0 {\n'
        '\t\treturn nil, E.New("network namespaces are only supported on Linux")\n'
        '\t}\n',
        '\tif len(namespaces) > 0 {\n'
        '\t\t// Patched: ignore network namespaces on non-Linux instead of failing startup\n'
        '\t\tlogger.Warn("network namespaces are only supported on Linux, ignoring")\n'
        '\t}\n',
        required=False,
    )

    patch_desktop_snowfall(args.box_dir)
    patch_desktop_linux_autostart(args.box_dir)
    patch_windows_update_compare(args.box_dir)

    if args.update_repo:
        patch_desktop_updates(args.box_dir, args.update_repo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
