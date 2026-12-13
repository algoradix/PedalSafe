import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOOGLE_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{35}")


def test_example_env_file_documents_google_maps_key():
    example = (ROOT / ".env.example").read_text()
    assert re.search(r"^GOOGLE_MAPS_API_KEY=", example, re.MULTILINE)


def test_no_python_source_contains_a_google_key():
    sources = [
        p for p in ROOT.rglob("*.py")
        if not any(part in {"venv", ".venv", ".git"} for part in p.parts)
    ]
    offenders = [p for p in sources if GOOGLE_KEY_PATTERN.search(p.read_text())]
    assert offenders == []
