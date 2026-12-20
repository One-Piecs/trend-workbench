#!/usr/bin/env python3
"""Release metadata helper for One-Piecs/trend-workbench (OpenBar fork conventions)."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import zipfile

SHANGHAI_TZ = timezone(timedelta(hours=8))

BASE_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
FORK_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+$")
TIMESTAMP_RE = re.compile(r"^\d{12}$")

DEFAULT_PACKAGE_FILE = "work/chan-market/package.json"
DEFAULT_LOCK_FILE = "work/chan-market/package-lock.json"
MACOS_APP_NAME = "趋势判断工作台.app"
WINDOWS_DIR_NAME = "趋势判断工作台"


def _fail(message: str) -> None:
    print(f"release_meta: {message}", file=sys.stderr)
    raise SystemExit(1)


def _heading_token(rest: str) -> str:
    fields = rest.split()
    if not fields:
        return ""
    tok = fields[0]
    if tok.startswith("[") and "]" in tok:
        tok = tok[1 : tok.index("]")]
    return tok.removeprefix("v")


def resolve_base_version(ref: str, file_path: str = DEFAULT_PACKAGE_FILE) -> str:
    proc = subprocess.run(
        ["git", "show", f"{ref}:{file_path}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        _fail(f"failed to read {ref}:{file_path}: {proc.stderr.strip() or proc.stdout.strip()}")
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        _fail(f"invalid JSON in {ref}:{file_path}: {exc}")
    raw = str(data.get("version", "")).strip()
    if BASE_VERSION_RE.fullmatch(raw):
        return raw
    if FORK_VERSION_RE.fullmatch(raw):
        return ".".join(raw.split(".")[:3])
    _fail(f"unsupported base version {raw!r} in {ref}:{file_path} (expected X.Y.Z or X.Y.Z.YYYYMMDDHHMM)")


def compute_version(base_version: str, timestamp: str = "", override: str = "") -> str:
    base = base_version.strip()
    if not BASE_VERSION_RE.fullmatch(base):
        _fail(f"invalid base version {base!r} (expected X.Y.Z)")
    explicit = override.strip().removeprefix("v")
    if explicit:
        if not FORK_VERSION_RE.fullmatch(explicit):
            _fail(f"invalid explicit version {explicit!r} (expected X.Y.Z.YYYYMMDDHHMM)")
        return explicit
    ts = timestamp.strip()
    if ts:
        if not TIMESTAMP_RE.fullmatch(ts):
            _fail(f"invalid timestamp {ts!r} (expected 12 digits YYYYMMDDHHMM)")
    else:
        ts = datetime.now(SHANGHAI_TZ).strftime("%Y%m%d%H%M")
    version = f"{base}.{ts}"
    if not FORK_VERSION_RE.fullmatch(version):
        _fail(f"invalid computed version {version!r}")
    return version


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        _fail(f"file not found: {path}")
    except json.JSONDecodeError as exc:
        _fail(f"invalid JSON in {path}: {exc}")
    if not isinstance(data, dict):
        _fail(f"expected JSON object in {path}")
    return data


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def bump_version(version: str, root: Path) -> None:
    if not FORK_VERSION_RE.fullmatch(version):
        _fail(f"invalid version {version!r} (expected 4-segment X.Y.Z.N)")
    pkg_path = root / DEFAULT_PACKAGE_FILE
    pkg = _read_json(pkg_path)
    pkg["version"] = version
    _write_json(pkg_path, pkg)

    lock_path = root / DEFAULT_LOCK_FILE
    if lock_path.is_file():
        lock = _read_json(lock_path)
        lock["version"] = version
        packages = lock.get("packages")
        if isinstance(packages, dict) and isinstance(packages.get(""), dict):
            packages[""]["version"] = version
        _write_json(lock_path, lock)


def verify_package_version(version: str, root: Path) -> None:
    if not FORK_VERSION_RE.fullmatch(version):
        _fail(f"invalid version {version!r} (expected 4-segment X.Y.Z.N)")
    pkg_path = root / DEFAULT_PACKAGE_FILE
    pkg = _read_json(pkg_path)
    actual = str(pkg.get("version", "")).strip()
    if actual != version:
        _fail(f"{pkg_path}: version={actual!r}, expected {version!r}")

    lock_path = root / DEFAULT_LOCK_FILE
    if lock_path.is_file():
        lock = _read_json(lock_path)
        lock_ver = str(lock.get("version", "")).strip()
        if lock_ver != version:
            _fail(f"{lock_path}: version={lock_ver!r}, expected {version!r}")
        packages = lock.get("packages")
        if isinstance(packages, dict) and isinstance(packages.get(""), dict):
            root_ver = str(packages[""].get("version", "")).strip()
            if root_ver != version:
                _fail(f"{lock_path}: packages[''].version={root_ver!r}, expected {version!r}")


def prepare_notes(
    changelog_path: Path,
    version: str,
    out_path: Path,
    base_version: str = "",
    promote: bool = False,
) -> None:
    if not changelog_path.is_file():
        _fail(f"changelog not found: {changelog_path}")
    lines = changelog_path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")

    target_idx = None
    unreleased_idx = None
    for idx, line in enumerate(lines):
        if not line.startswith("## "):
            continue
        rest = line[3:].strip()
        if _heading_token(rest) == version:
            target_idx = idx
            break
        if unreleased_idx is None and rest.startswith("未发布"):
            unreleased_idx = idx

    if target_idx is None:
        if promote and unreleased_idx is not None:
            base = base_version.strip()
            if not base:
                _fail("--base-version is required when promoting '## 未发布'")
            lines[unreleased_idx] = f"## {version} (基于上游 v{base})"
            target_idx = unreleased_idx
            changelog_path.write_text("\n".join(lines), encoding="utf-8")
        elif promote:
            _fail(f"{changelog_path} has neither '## {version}' nor '## 未发布' section")
        else:
            _fail(f"{changelog_path} is missing '## {version}' section")

    notes_lines: list[str] = []
    for line in lines[target_idx + 1 :]:
        if line.startswith("## "):
            break
        notes_lines.append(line)

    notes = "\n".join(notes_lines).strip()
    if not notes:
        _fail(f"release notes for {version} in {changelog_path} are empty")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(notes + "\n", encoding="utf-8")


def verify_archive_version(archive_path: Path, version: str, platform: str) -> None:
    if not archive_path.is_file():
        _fail(f"archive not found: {archive_path}")
    with zipfile.ZipFile(archive_path) as zf:
        if platform == "macos":
            info_path = f"{MACOS_APP_NAME}/Contents/Resources/build-info.json"
            plist_path = f"{MACOS_APP_NAME}/Contents/Info.plist"
            try:
                build_info = json.loads(zf.read(info_path).decode("utf-8"))
            except KeyError:
                _fail(f"missing {info_path} in {archive_path}")
            actual = str(build_info.get("version", "")).strip()
            if actual != version:
                _fail(f"{info_path}: version={actual!r}, expected {version!r}")
            try:
                plist = plistlib.loads(zf.read(plist_path))
            except KeyError:
                _fail(f"missing {plist_path} in {archive_path}")
            for key in ("CFBundleShortVersionString", "CFBundleVersion"):
                val = str(plist.get(key, "")).strip()
                if val != version:
                    _fail(f"{plist_path}: {key}={val!r}, expected {version!r}")
        elif platform == "windows":
            info_path = f"{WINDOWS_DIR_NAME}/build-info.json"
            try:
                build_info = json.loads(zf.read(info_path).decode("utf-8"))
            except KeyError:
                _fail(f"missing {info_path} in {archive_path}")
            actual = str(build_info.get("version", "")).strip()
            if actual != version:
                _fail(f"{info_path}: version={actual!r}, expected {version!r}")
        else:
            _fail(f"unsupported platform {platform!r}")


def write_sha256sums(out_path: Path, files: list[Path]) -> None:
    if not files:
        _fail("no files provided for SHA256SUMS")
    rows: list[tuple[str, str]] = []
    for path in files:
        if not path.is_file():
            _fail(f"file not found: {path}")
        with path.open("rb") as fh:
            # ``hashlib.file_digest`` was added in Python 3.11.  Keep the
            # release helper usable with the system Python shipped by older
            # macOS images as well.
            hasher = hashlib.sha256()
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                hasher.update(chunk)
            digest = hasher.hexdigest()
        rows.append((path.name, f"{digest}  {path.name}\n"))
    rows.sort(key=lambda item: item[0])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("".join(line for _, line in rows), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_base = sub.add_parser("resolve-base", help="Resolve upstream 3-segment base version from git ref")
    p_base.add_argument("--ref", required=True)
    p_base.add_argument("--file", default=DEFAULT_PACKAGE_FILE)

    p_calc = sub.add_parser("compute-version", help="Compute 4-segment OpenBar-style fork version")
    p_calc.add_argument("--base-version", required=True)
    p_calc.add_argument("--timestamp", default="")
    p_calc.add_argument("--version", default="")

    p_bump = sub.add_parser("bump-version", help="Update package.json and package-lock.json version")
    p_bump.add_argument("--version", required=True)
    p_bump.add_argument("--root", type=Path, default=Path("."))

    p_verify_pkg = sub.add_parser("verify-package-version", help="Verify package.json and package-lock.json version")
    p_verify_pkg.add_argument("--version", required=True)
    p_verify_pkg.add_argument("--root", type=Path, default=Path("."))

    p_notes = sub.add_parser("prepare-notes", help="Extract (and optionally promote) release notes from changelog")
    p_notes.add_argument("--changelog", type=Path, required=True)
    p_notes.add_argument("--version", required=True)
    p_notes.add_argument("--base-version", default="")
    p_notes.add_argument("--out", type=Path, required=True)
    p_notes.add_argument("--promote", action="store_true")

    p_verify_zip = sub.add_parser("verify-archive-version", help="Verify version inside macOS/Windows release ZIP")
    p_verify_zip.add_argument("--archive", type=Path, required=True)
    p_verify_zip.add_argument("--version", required=True)
    p_verify_zip.add_argument("--platform", choices=("macos", "windows"), required=True)

    p_sha = sub.add_parser("write-sha256sums", help="Write sorted SHA256SUMS file")
    p_sha.add_argument("--out", type=Path, required=True)
    p_sha.add_argument("files", nargs="+", type=Path)

    args = parser.parse_args(argv)
    if args.command == "resolve-base":
        print(resolve_base_version(args.ref, args.file))
    elif args.command == "compute-version":
        print(compute_version(args.base_version, args.timestamp, args.version))
    elif args.command == "bump-version":
        bump_version(args.version, args.root)
    elif args.command == "verify-package-version":
        verify_package_version(args.version, args.root)
    elif args.command == "prepare-notes":
        prepare_notes(args.changelog, args.version, args.out, args.base_version, args.promote)
    elif args.command == "verify-archive-version":
        verify_archive_version(args.archive, args.version, args.platform)
    elif args.command == "write-sha256sums":
        write_sha256sums(args.out, args.files)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
