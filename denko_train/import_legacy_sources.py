#!/usr/bin/env python3
"""Import legacy Denko Train source archives into this Git clone.

This only copies source/assets, preserving exact bytes and provenance. No
flashing, image rewriting, build, or Git push; those require separate action.
Run from any working directory with --archive-dir pointing to original ZIPs.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile

ROOT = Path(__file__).resolve().parent.parent
SPEC = {
    "r34": "DenkoR34_MaskedLayers_FIX1.zip",
    "r35": "DenkoR35_ScheduleFix.zip",
    "r31": "DenkoR31_LayeredExpressions.zip",
    "r29": "DenkoR29_RealTransparentLayers.zip",
    "r24": "DenkoR24_Crossing_NormalTempo.zip",
    "r11": "DENKO_TRAIN_R11_PAN_RUNTIME_RANDOM_SOURCE.zip",
}
# Editable source + media that is intentionally needed to reproduce output.
KEEP_EXTS = {
    ".py", ".cmd", ".bat", ".s", ".zms", ".mml", ".opm",
    ".json", ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp",
    ".wav", ".pcm", ".zmd", ".zse", ".zmv", ".pal", ".cel",
}
# Compiled PANs and caches must not masquerade as authoring source.
SKIP_NAMES = {"__pycache__", ".git", ".DS_Store"}


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def safe(name: str) -> PurePosixPath:
    path = PurePosixPath(name.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise RuntimeError(f"Unsafe ZIP path: {name}")
    return path


def write_if_consistent(path: Path, data: bytes) -> None:
    if path.exists():
        if path.read_bytes() != data:
            raise RuntimeError(f"Refusing to overwrite different bytes: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--archive-dir", type=Path, required=True)
    p.add_argument("--only", nargs="*", choices=sorted(SPEC), default=list(SPEC))
    args = p.parse_args()
    source_dir = (ROOT / "denko_train" / "source").resolve()
    archive_dir = args.archive_dir.resolve()
    missing, imported, manifest = [], 0, []
    for version in args.only:
        zpath = archive_dir / SPEC[version]
        if not zpath.is_file():
            missing.append(str(zpath))
            continue
        raw_zip = zpath.read_bytes()
        with zipfile.ZipFile(zpath) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                rel = safe(info.filename)
                if (any(part in SKIP_NAMES for part in rel.parts)
                        or rel.suffix.lower() not in KEEP_EXTS):
                    continue
                data = z.read(info)
                if len(data) > 25 * 1024 * 1024:
                    raise RuntimeError(f"Unexpected large input {rel}: {len(data)}")
                dest = source_dir / version / Path(*rel.parts)
                if not dest.resolve().is_relative_to(source_dir):
                    raise RuntimeError(f"Unsafe destination: {dest}")
                write_if_consistent(dest, data)
                imported += 1
                manifest.append({
                    "revision": version,
                    "archive": zpath.name,
                    "archive_sha256": digest(raw_zip),
                    "path": str(dest.relative_to(ROOT)).replace("\\", "/"),
                    "size": len(data),
                    "sha256": digest(data),
                })
    output = ROOT / "denko_train" / "SOURCE_IMPORT_MANIFEST.json"
    if manifest:
        output.write_text(json.dumps({
            "generated_by": "denko_train/import_legacy_sources.py",
            "archives_available": sorted(set(row["archive"] for row in manifest)),
            "files": manifest,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Imported or matched {imported} files under {source_dir}")
    if missing:
        print("Archives absent (never fabricate):")
        for name in missing:
            print(" ", name)
    print("Review licenses/provenance before committing media.")
    print("No Git commit/push, firmware flash, or PAN rebuild was done.")
    return 0 if not missing else 2


if __name__ == "__main__":
    sys.exit(main())
