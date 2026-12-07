"""Translations must stay in sync across the shipped languages."""

import json
from pathlib import Path

COMPONENT = Path(__file__).parents[1] / "custom_components" / "edificio_elite"


def _flatten(data, prefix=""):
    keys = set()
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            keys |= _flatten(value, path)
        else:
            keys.add(path)
    return keys


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_translation_keys_match():
    """strings.json, en.json and es.json define the same keys."""
    strings = _flatten(_load(COMPONENT / "strings.json"))
    en = _flatten(_load(COMPONENT / "translations" / "en.json"))
    es = _flatten(_load(COMPONENT / "translations" / "es.json"))

    assert en == strings
    assert es == strings


def test_reauth_texts_exist():
    """The reauth step and its abort reasons are translated."""
    for path in [COMPONENT / "strings.json", COMPONENT / "translations" / "es.json"]:
        data = _load(path)
        assert data["config"]["step"]["reauth_confirm"]["title"]
        assert data["config"]["abort"]["reauth_successful"]
        assert data["config"]["abort"]["reauth_entry_not_found"]
