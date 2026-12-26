"""Ignore Linux-only TLS/kTLS/network_namespaces options on other platforms."""

import pathlib

from .common import patch_text


def patch_boxdd_tls_and_netns(box_dir: pathlib.Path) -> None:
    # Ignore tls_spoof on platforms where raw spoofing is unavailable (e.g. Windows arm64).
    patch_text(
        box_dir / "common/tlsspoof/spoof.go",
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
        patch_text(box_dir / rel_path, label, old, new, required=False)

    # Ignore network_namespaces on non-Linux instead of failing startup (stub manager).
    netns_stub = box_dir / "common/netns/manager_stub.go"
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
