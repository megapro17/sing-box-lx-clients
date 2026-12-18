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

    if args.update_repo:
        updates_ts = args.box_dir / "clients/desktop/src/main/updates.ts"
        if not updates_ts.is_file():
            raise FileNotFoundError(f"Expected file not found: {updates_ts}")
        updates_text = updates_ts.read_text(encoding="utf-8")
        old_url = "https://api.github.com/repos/SagerNet/sing-box/releases"
        new_url = f"https://api.github.com/repos/{args.update_repo}/releases"
        if new_url in updates_text:
            print(f"[unchanged] {updates_ts}")
        elif old_url in updates_text:
            updates_ts.write_text(updates_text.replace(old_url, new_url, 1), encoding="utf-8")
            print(f"[patched] {updates_ts} (RELEASES_URL -> {args.update_repo})")
        else:
            raise RuntimeError(f"Could not find RELEASES_URL in {updates_ts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
