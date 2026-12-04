"""The one-line installer (public/install) parses and points at this repository."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "public" / "install"


def test_install_script_is_valid_sh():
    subprocess.run(["sh", "-n", str(SCRIPT)], check=True)


def test_install_script_matches_site_links():
    site = (ROOT / "lib" / "site.ts").read_text()
    script = SCRIPT.read_text()
    github = re.search(r'GITHUB_URL = "([^"]+)"', site).group(1)
    site_url = re.search(r'SITE_URL = "([^"]+)"', site).group(1)
    assert f'REPO="{github}.git"' in script
    assert f"curl -fsSL {site_url}/install | sh" in script
    assert "sudo" not in script.replace("No sudo", "")
