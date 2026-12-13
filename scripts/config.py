"""Runtime configuration, read from the environment.

Values may also come from a git-ignored ``.env`` file in the project root;
see ``.env.example``.
"""

import os

from dotenv import load_dotenv

GOOGLE_MAPS_API_KEY = "GOOGLE_MAPS_API_KEY"

load_dotenv()


def google_maps_key():
    """Return the Google Maps API key from ``GOOGLE_MAPS_API_KEY``."""
    key = os.environ.get(GOOGLE_MAPS_API_KEY, "").strip()
    if not key:
        raise RuntimeError(
            f"{GOOGLE_MAPS_API_KEY} is not set. Export it, or copy .env.example "
            "to .env and fill it in."
        )
    return key
