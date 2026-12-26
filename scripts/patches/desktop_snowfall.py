"""Inject the New Year snowfall overlay into the desktop renderer."""

import pathlib


def patch_desktop_snowfall(box_dir: pathlib.Path) -> None:
    source = pathlib.Path(__file__).resolve().parent.parent / "overlays" / "SnowfallOverlay.tsx"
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
