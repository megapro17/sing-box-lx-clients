"""Inject the New Year snowfall overlay into SFA."""

import pathlib


def patch_snowfall_activity(text: str) -> str:
    if "SnowfallOverlay()" in text:
        return text
    old_block = (
        "            setContent {\n"
        "                Theme {\n"
        "                    App()\n"
        "                }\n"
        "            }\n"
    )
    new_block = (
        "            setContent {\n"
        "                Theme {\n"
        "                    Box(modifier = Modifier.fillMaxSize()) {\n"
        "                        App()\n"
        "                        io.nekohasekai.sfa.compose.component.SnowfallOverlay()\n"
        "                    }\n"
        "                }\n"
        "            }\n"
    )
    if old_block not in text:
        raise RuntimeError("Could not find setContent/App block in MainActivity.kt")
    return text.replace(old_block, new_block, 1)


def patch_snowfall_overlay(root: pathlib.Path) -> None:
    source = pathlib.Path(__file__).resolve().parent.parent / "overlays" / "Snowfall.kt"
    if not source.is_file():
        raise FileNotFoundError(f"Expected overlay source not found: {source}")
    target = root / "app/src/main/java/io/nekohasekai/sfa/compose/component/Snowfall.kt"
    target.parent.mkdir(parents=True, exist_ok=True)
    content = source.read_text(encoding="utf-8")
    if target.is_file() and target.read_text(encoding="utf-8") == content:
        print(f"[unchanged] {target}")
    else:
        target.write_text(content, encoding="utf-8")
        print(f"[patched] {target} (new-year snowfall overlay)")
