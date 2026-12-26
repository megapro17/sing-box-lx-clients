"""Ignore Linux-only tun/route/dialer options on other platforms."""

import pathlib

from .common import patch_text


def patch_boxdd_tun_and_route(box_dir: pathlib.Path) -> None:
    # Ignore tun.auto_redirect on non-Linux platforms (so one config works on Linux/Android/Windows)
    tun_inbound = box_dir / "protocol/tun/inbound.go"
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
        box_dir / "route/network.go",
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
    dialer_default = box_dir / "common/dialer/default.go"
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
