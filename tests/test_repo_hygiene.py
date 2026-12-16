import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GOOGLE_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{35}")


def python_sources(*ls_files_options):
    """The repo's Python files as git lists them: tracked by default; with
    `--others --exclude-standard` also new files that aren't ignored."""
    if shutil.which("git") is None:
        pytest.skip("git is not available")
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", *ls_files_options, "--", "*.py"],
        cwd=ROOT, capture_output=True, text=True)
    if listed.returncode != 0:
        pytest.skip(f"not a git checkout: {listed.stderr.strip()}")
    return [ROOT / name for name in sorted(set(listed.stdout.split("\0"))) if name]


def test_no_python_source_contains_a_google_key():
    # Untracked files too, so a key is caught before it is committed.
    sources = python_sources("--others", "--exclude-standard")
    offenders = [p for p in sources if p.exists() and GOOGLE_KEY_PATTERN.search(p.read_text())]
    assert offenders == []


def test_no_google_client_library_or_dotenv_dependency():
    """Google Places is called over plain HTTP from scripts/places.py (ADR 0003), and
    main.py reads .env itself: no client library or python-dotenv is needed."""
    importers = [p for p in python_sources() if re.search(
        r"^\s*(import|from)\s+(googlemaps|dotenv)\b", p.read_text(), re.MULTILINE)]
    assert importers == []
    for requirements in ROOT.glob("requirements*.txt"):
        assert not re.search(r"^(googlemaps|python-dotenv)\b", requirements.read_text(), re.MULTILINE)
    assert not (ROOT / ".env.example").exists()
