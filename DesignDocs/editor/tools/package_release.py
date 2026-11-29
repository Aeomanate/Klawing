"""Create a clean, reproducible DesignDocs release archive."""
from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

EXCLUDED_DIRS = {
    ".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache",
    ".venv", "venv", "node_modules", ".local", "build", "dist", "out",
    "models", "llama.cpp", "openssl-src", "openssl",
}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".log", ".tmp", ".gguf", ".safetensors"}
EXCLUDED_NAMES = {"designdocs.config.json", ".DS_Store", "Thumbs.db"}


def included(path: Path) -> bool:
    if any(part in EXCLUDED_DIRS for part in path.parts):
        return False
    if path.name in EXCLUDED_NAMES or path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    return path.is_file()


def package(project_root: Path, output: Path) -> Path:
    project_root = project_root.resolve()
    manifest = json.loads((project_root / "data/project.json").read_text(encoding="utf-8"))
    version = manifest["releaseVersion"]
    expected = f"{manifest['solutionVersion']}.{manifest['editorVersion']}.{manifest['documentVersion'].split('.')[-1]}"
    if version != expected:
        raise ValueError(f"Manifest releaseVersion {version!r} does not match components {expected!r}")

    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in project_root.rglob("*") if included(p))
    if not files:
        raise ValueError("No release files found")

    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            archive.write(path, Path("DesignDocs") / path.relative_to(project_root))

    with zipfile.ZipFile(output, "r") as archive:
        bad = archive.testzip()
        if bad:
            raise zipfile.BadZipFile(f"Corrupt archive member: {bad}")
        names = archive.namelist()
        if any(any(part in EXCLUDED_DIRS for part in Path(name).parts) for name in names):
            raise ValueError("Excluded runtime/cache directory found in archive")
        if any(Path(name).suffix.lower() in EXCLUDED_SUFFIXES for name in names):
            raise ValueError("Excluded runtime/cache file found in archive")
        if not {"DesignDocs/data/GDD.html", "DesignDocs/data/TDD.html"}.issubset(names):
            raise ValueError("Release archive must include built GDD/TDD HTML for immediate local viewing")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, help="Output ZIP; defaults to DesignDocs_<version>.zip beside project")
    args = parser.parse_args()
    manifest = json.loads((args.project / "data/project.json").read_text(encoding="utf-8"))
    output = args.output or args.project.parent / f"DesignDocs_{manifest['releaseVersion']}.zip"
    result = package(args.project, output)
    print(f"Created {result} ({result.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
