"""Fix Linux desktop Wayland autostart and tray initialization."""

import pathlib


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
