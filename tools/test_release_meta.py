"""Unit tests for tools/release_meta.py."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import tempfile
import unittest
import zipfile

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_meta


class ReleaseMetaTests(unittest.TestCase):
    def test_compute_version_formats_and_validation(self) -> None:
        self.assertEqual(
            release_meta.compute_version("3.0.0", timestamp="202612201930"),
            "3.0.0.202612201930",
        )
        self.assertEqual(
            release_meta.compute_version("3.0.0", override="v3.1.2.202612210800"),
            "3.1.2.202612210800",
        )
        auto = release_meta.compute_version("3.0.0")
        self.assertRegex(auto, r"^3\.0\.0\.\d{12}$")

        for bad_args in (
            ("3.0", "202612201930", ""),
            ("3.0.0.1", "202612201930", ""),
            ("3.0.0", "20261220", ""),
            ("3.0.0", "", "3.0.0"),
            ("3.0.0", "", "3.0.0-rc1"),
        ):
            with self.assertRaises(SystemExit):
                release_meta.compute_version(*bad_args)

    def test_resolve_base_version_from_git_ref(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / release_meta.DEFAULT_PACKAGE_FILE
            pkg.parent.mkdir(parents=True)
            pkg.write_text(json.dumps({"name": "tw", "version": "3.0.0"}), encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)

            out = subprocess.check_output(
                [sys.executable, str(Path(__file__).resolve().parent / "release_meta.py"), "resolve-base", "--ref", "HEAD"],
                cwd=root,
                text=True,
            ).strip()
            self.assertEqual(out, "3.0.0")

            pkg.write_text(json.dumps({"name": "tw", "version": "3.2.1.202612201900"}), encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "fork"], cwd=root, check=True)
            out_fork = subprocess.check_output(
                [sys.executable, str(Path(__file__).resolve().parent / "release_meta.py"), "resolve-base", "--ref", "HEAD"],
                cwd=root,
                text=True,
            ).strip()
            self.assertEqual(out_fork, "3.2.1")

    def test_bump_and_verify_package_version(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / release_meta.DEFAULT_PACKAGE_FILE
            lock = root / release_meta.DEFAULT_LOCK_FILE
            pkg.parent.mkdir(parents=True)
            pkg.write_text(json.dumps({"name": "trend-workbench", "version": "3.0.0"}), encoding="utf-8")
            lock.write_text(
                json.dumps(
                    {
                        "name": "trend-workbench",
                        "version": "3.0.0",
                        "packages": {"": {"name": "trend-workbench", "version": "3.0.0"}},
                    }
                ),
                encoding="utf-8",
            )
            release_meta.bump_version("3.0.0.202612201930", root)
            release_meta.verify_package_version("3.0.0.202612201930", root)

            self.assertEqual(json.loads(pkg.read_text("utf-8"))["version"], "3.0.0.202612201930")
            lock_data = json.loads(lock.read_text("utf-8"))
            self.assertEqual(lock_data["version"], "3.0.0.202612201930")
            self.assertEqual(lock_data["packages"][""]["version"], "3.0.0.202612201930")

            with self.assertRaises(SystemExit):
                release_meta.verify_package_version("3.0.0.202612201931", root)

            lock_data["packages"][""]["version"] = "3.0.0"
            lock.write_text(json.dumps(lock_data), encoding="utf-8")
            with self.assertRaises(SystemExit):
                release_meta.verify_package_version("3.0.0.202612201930", root)

    def test_prepare_notes_promote_and_extract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cl = root / "CHANGELOG.fork.md"
            out = root / "notes.md"
            cl.write_text(
                "# 分支更新记录\n\n## 未发布\n\n- 改动 A\n- 改动 B\n\n## 3.0.0.202612191200 (基于上游 v3.0.0)\n\n- 旧改动\n",
                encoding="utf-8",
            )
            with self.assertRaises(SystemExit):
                release_meta.prepare_notes(cl, "3.0.0.202612201930", out, promote=False)

            release_meta.prepare_notes(
                cl, "3.0.0.202612201930", out, base_version="3.0.0", promote=True
            )
            self.assertEqual(out.read_text("utf-8"), "- 改动 A\n- 改动 B\n")
            self.assertIn("## 3.0.0.202612201930 (基于上游 v3.0.0)", cl.read_text("utf-8"))

            out2 = root / "notes-existing.md"
            release_meta.prepare_notes(cl, "3.0.0.202612191200", out2, promote=False)
            self.assertEqual(out2.read_text("utf-8"), "- 旧改动\n")

            cl_bracket = root / "bracket.md"
            cl_bracket.write_text("## [v3.0.0.202612201930] - 2026-12-20\n\n- 括号标题\n", encoding="utf-8")
            release_meta.prepare_notes(cl_bracket, "3.0.0.202612201930", out2, promote=False)
            self.assertEqual(out2.read_text("utf-8"), "- 括号标题\n")

            cl_empty = root / "empty.md"
            cl_empty.write_text("## 未发布\n\n\n## 3.0.0.202612191200\n\n- 旧\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                release_meta.prepare_notes(
                    cl_empty, "3.0.0.202612201930", out2, base_version="3.0.0", promote=True
                )

    def test_verify_archive_version_macos_and_windows(self) -> None:
        ver = "3.0.0.202612201930"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mac_zip = root / "mac.zip"
            with zipfile.ZipFile(mac_zip, "w") as zf:
                zf.writestr(
                    f"{release_meta.MACOS_APP_NAME}/Contents/Resources/build-info.json",
                    json.dumps({"version": ver}),
                )
                zf.writestr(
                    f"{release_meta.MACOS_APP_NAME}/Contents/Info.plist",
                    plistlib.dumps(
                        {"CFBundleShortVersionString": ver, "CFBundleVersion": ver}
                    ),
                )
            release_meta.verify_archive_version(mac_zip, ver, "macos")
            with self.assertRaises(SystemExit):
                release_meta.verify_archive_version(mac_zip, "3.0.0", "macos")

            win_zip = root / "win.zip"
            with zipfile.ZipFile(win_zip, "w") as zf:
                zf.writestr(
                    f"{release_meta.WINDOWS_DIR_NAME}/build-info.json",
                    json.dumps({"version": ver}),
                )
            release_meta.verify_archive_version(win_zip, ver, "windows")
            with self.assertRaises(SystemExit):
                release_meta.verify_archive_version(win_zip, "3.0.0", "windows")

    def test_write_sha256sums_sorted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f_b = root / "b.zip"
            f_a = root / "a.zip"
            f_b.write_bytes(b"beta")
            f_a.write_bytes(b"alpha")
            out = root / "SHA256SUMS"
            release_meta.write_sha256sums(out, [f_b, f_a])
            expected = (
                f"{hashlib.sha256(b'alpha').hexdigest()}  a.zip\n"
                f"{hashlib.sha256(b'beta').hexdigest()}  b.zip\n"
            )
            self.assertEqual(out.read_text("utf-8"), expected)


if __name__ == "__main__":
    unittest.main()
