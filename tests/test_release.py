"""scripts/release.py: the automatic Homebrew release (.github/workflows/release.yml)."""

import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("release", ROOT / "scripts" / "release.py")
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)

FILES = ["pyproject.toml", "sg_local/__init__.py", "package.json", "package-lock.json", "Formula/stillgreen.rb", "requirements.lock"]


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for name in FILES:
            (self.tmp / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, self.tmp / name)
        self.saved = (release.ROOT, release.FORMULA, release.LOCK)
        release.ROOT = self.tmp
        release.FORMULA = self.tmp / "Formula" / "stillgreen.rb"
        release.LOCK = self.tmp / "requirements.lock"

    def tearDown(self):
        release.ROOT, release.FORMULA, release.LOCK = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_the_formula_matches_the_lock(self):
        release.check()

    def test_a_changed_package_stops_the_release(self):
        lock = release.LOCK.read_text().replace("truststore==0.10.5", "truststore==0.10.6")
        release.LOCK.write_text(lock)
        with self.assertRaises(SystemExit) as caught:
            release.check()
        self.assertIn("truststore==0.10.6", str(caught.exception))

    def test_bump_and_formula_move_every_version_together(self):
        before = release.re.search(r'^version = "([^"]+)"', (self.tmp / "pyproject.toml").read_text(), flags=release.re.M).group(1)
        major, minor, patch = before.split(".")
        new = release.bump()
        self.assertEqual(new, f"{major}.{minor}.{int(patch) + 1}")
        release.formula("a" * 40, new)
        for name in ["pyproject.toml", "sg_local/__init__.py", "package.json", "Formula/stillgreen.rb"]:
            self.assertIn(f'"{new}"', (self.tmp / name).read_text(), name)
        lock = release.json.loads((self.tmp / "package-lock.json").read_text())
        self.assertEqual((lock["version"], lock["packages"][""]["version"]), (new, new))
        self.assertIn(f'revision: "{"a" * 40}"', release.FORMULA.read_text())


if __name__ == "__main__":
    unittest.main()
