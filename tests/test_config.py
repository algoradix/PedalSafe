import pytest

from scripts.config import google_maps_key


def test_google_maps_key_is_read_from_environment(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "test-key-123")
    assert google_maps_key() == "test-key-123"


@pytest.mark.parametrize("value", [None, ""])
def test_missing_google_maps_key_raises_clear_error(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    else:
        monkeypatch.setenv("GOOGLE_MAPS_API_KEY", value)
    with pytest.raises(RuntimeError, match="GOOGLE_MAPS_API_KEY"):
        google_maps_key()
