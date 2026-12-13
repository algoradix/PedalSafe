import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOOGLE_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{35}")


def test_no_python_source_contains_a_google_key():
    sources = [
        p for p in ROOT.rglob("*.py")
        if not any(part in {"venv", ".venv", ".git", ".claude"} for part in p.parts)
    ]
    offenders = [p for p in sources if GOOGLE_KEY_PATTERN.search(p.read_text())]
    assert offenders == []


def test_google_and_its_key_config_are_gone():
    """Addresses are looked up with NYC GeoSearch (ADR 0001); no API key is needed."""
    sources = [
        p for p in ROOT.rglob("*.py")
        if not any(part in {"venv", ".venv", ".git", ".claude"} for part in p.parts)
    ]
    importers = [p for p in sources if re.search(
        r"^\s*(import|from)\s+(googlemaps|dotenv)\b", p.read_text(), re.MULTILINE)]
    assert importers == []
    for requirements in ROOT.glob("requirements*.txt"):
        assert not re.search(r"^(googlemaps|python-dotenv)\b", requirements.read_text(), re.MULTILINE)
    assert not (ROOT / ".env.example").exists()
