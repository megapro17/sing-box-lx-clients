"""Shared helpers for text patchers."""

import pathlib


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
