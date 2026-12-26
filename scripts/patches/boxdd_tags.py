"""Enable sing-box-lx build tags in cmd/internal/build_boxdd."""

import pathlib
import re

EXTRA_TAGS = [
    "with_xhttp",
    "with_awg",
    "with_trusttunnel",
    "with_lx_chain",
    "with_lx_impair",
]


def patch_boxdd_tags(box_dir: pathlib.Path) -> None:
    target = box_dir / "cmd/internal/build_boxdd/main.go"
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
