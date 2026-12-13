"""Verify that a packaging-validation ZIP matches the tested publish directory."""

import argparse
import hashlib
import os
from pathlib import Path
import stat
import sys
import zipfile


def _safe_name(name):
    if not name or "\\" in name or name.startswith("/") or "\0" in name:
        raise ValueError(f"Unsafe ZIP entry: {name!r}")
    parts = name.rstrip("/").split("/")
    reserved = {"CON", "PRN", "AUX", "NUL"}
    reserved.update(f"{prefix}{number}" for prefix in ("COM", "LPT") for number in range(1, 10))
    for part in parts:
        if (not part or part in (".", "..") or ":" in part
                or part[-1] in (".", " ") or part.split(".")[0].upper() in reserved):
            raise ValueError(f"Unsafe ZIP entry: {name!r}")
    return "/".join(parts)


def publish_files(root):
    root = Path(root)
    if not root.is_dir() or root.is_symlink() or os.path.isjunction(root):
        raise ValueError("Publish directory is missing or is a link")
    files = {}
    for parent, directories, names in os.walk(root, followlinks=False):
        for name in directories + names:
            path = Path(parent, name)
            if path.is_symlink() or os.path.isjunction(path):
                raise ValueError(f"Publish output contains a link: {path}")
        for name in names:
            path = Path(parent, name)
            if not path.is_file():
                raise ValueError(f"Publish output contains a non-file: {path}")
            relative = path.relative_to(root).as_posix()
            _safe_name(relative)
            files[relative] = path
    return files


def _digest(stream):
    digest = hashlib.sha256()
    while chunk := stream.read(1024 * 1024):
        digest.update(chunk)
    return digest.digest()


def verify(archive, files):
    """Compare every archive file to its publish file without extracting the ZIP."""
    seen = set()
    archived_files = set()
    with zipfile.ZipFile(archive) as zipped:
        for entry in zipped.infolist():
            name = _safe_name(entry.filename)
            folded = name.casefold()
            if folded in seen:
                raise ValueError(f"Duplicate or case-colliding ZIP entry: {name}")
            seen.add(folded)
            mode = entry.external_attr >> 16
            kind = stat.S_IFMT(mode)
            if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise ValueError(f"Unsupported ZIP entry type: {name}")
            if entry.is_dir():
                if kind == stat.S_IFREG:
                    raise ValueError(f"Invalid ZIP directory: {name}")
                continue
            if kind == stat.S_IFDIR:
                raise ValueError(f"Invalid ZIP file: {name}")
            if name not in files:
                raise ValueError(f"Unexpected ZIP file: {name}")
            source = files[name]
            if entry.file_size != source.stat().st_size:
                raise ValueError(f"ZIP file differs from publish output: {name}")
            with zipped.open(entry) as actual, source.open("rb") as expected:
                if _digest(actual) != _digest(expected):
                    raise ValueError(f"ZIP file differs from publish output: {name}")
            archived_files.add(name)
    missing = files.keys() - archived_files
    if missing:
        raise ValueError(f"ZIP is missing publish files: {', '.join(sorted(missing))}")
    if not archived_files:
        raise ValueError("ZIP contains no publish files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--publish-directory", required=True, type=Path)
    args = parser.parse_args()
    try:
        verify(args.archive, publish_files(args.publish_directory))
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as error:
        print(f"Package verification failed: {error}", file=sys.stderr)
        return 1
    print("ZIP contents match the tested publish directory.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
