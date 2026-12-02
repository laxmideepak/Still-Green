"""Release helpers for .github/workflows/release.yml.

  python3 scripts/release.py needed           # "yes" if Homebrew users would get new code
  python3 scripts/release.py check            # formula packages match requirements.lock
  python3 scripts/release.py bump             # next patch version into the version files
  python3 scripts/release.py formula SHA VER  # point the Homebrew formula at a release

Homebrew installs only the files in PACKAGED (see Formula/stillgreen.rb), so a
push that changes only the website or the docs needs no release.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMULA = ROOT / "Formula" / "stillgreen.rb"
LOCK = ROOT / "requirements.lock"
PACKAGED = ["sg-local", "sg_local", "extension", "requirements.lock"]


def released_revision() -> str:
    match = re.search(r'revision: "([0-9a-f]{40})"', FORMULA.read_text())
    if not match:
        sys.exit("No revision in Formula/stillgreen.rb")
    return match.group(1)


def needed() -> bool:
    changed = subprocess.run(
        ["git", "diff", "--quiet", released_revision(), "HEAD", "--", *PACKAGED],
        cwd=ROOT,
    )
    return changed.returncode != 0


def check() -> None:
    """Every package the formula installs (Python 3.10+) must match the lock."""
    formula = FORMULA.read_text()
    wanted = re.findall(
        r"^([A-Za-z0-9_.-]+)==([^\s;]+)(?: ; python_full_version >= '3\.10')? \\$",
        LOCK.read_text(),
        flags=re.M,
    )
    missing = [f"{name}=={version}" for name, version in wanted if f"/{name}-{version}.tar.gz" not in formula]
    if missing:
        sys.exit(
            "requirements.lock changed: update the resources in Formula/stillgreen.rb "
            f"(url and sha256) for {', '.join(missing)}, then release again."
        )


def bump() -> str:
    pyproject = ROOT / "pyproject.toml"
    text = pyproject.read_text()
    current = re.search(r'^version = "(\d+)\.(\d+)\.(\d+)"', text, flags=re.M)
    if not current:
        sys.exit("No version in pyproject.toml")
    major, minor, patch = (int(part) for part in current.groups())
    old, new = current.group(0)[11:-1], f"{major}.{minor}.{patch + 1}"
    pyproject.write_text(text.replace(f'version = "{old}"', f'version = "{new}"', 1))
    init = ROOT / "sg_local" / "__init__.py"
    init.write_text(init.read_text().replace(f'__version__ = "{old}"', f'__version__ = "{new}"', 1))
    for name in ("package.json", "package-lock.json"):
        path = ROOT / name
        data = json.loads(path.read_text())
        data["version"] = new
        if name == "package-lock.json":
            data["packages"][""]["version"] = new
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return new


def formula(sha: str, version: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", sha) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit("Usage: release.py formula <40-character commit> <x.y.z>")
    text = FORMULA.read_text()
    text = re.sub(r'revision: "[0-9a-f]{40}"', f'revision: "{sha}"', text, count=1)
    text = re.sub(r'^  version "[^"]+"', f'  version "{version}"', text, count=1, flags=re.M)
    FORMULA.write_text(text)


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "needed":
        print("yes" if needed() else "no")
    elif command == "check":
        check()
    elif command == "bump":
        print(bump())
    elif command == "formula" and len(sys.argv) == 4:
        formula(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
