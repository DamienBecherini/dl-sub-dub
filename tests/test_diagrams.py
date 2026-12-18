"""The diagrams of the documentation (docs/diagrams.py): the files in the repository are the ones the script makes, in
each language and for a light and a dark page, and no text is wider than its box."""
import importlib.util
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"
spec = importlib.util.spec_from_file_location("diagrams", DOCS / "diagrams.py")
diagrams = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagrams)


def test_the_two_languages_have_the_same_texts():
    assert set(diagrams.T["en"]) == set(diagrams.T["fr"])


@pytest.mark.parametrize("language", sorted(diagrams.T))
@pytest.mark.parametrize("theme", sorted(diagrams.THEMES))
@pytest.mark.parametrize("name, make", [("who-starts-what", diagrams.who_starts_what), ("card-room", diagrams.card_room)])
def test_the_file_is_the_one_the_script_makes(language, theme, name, make):
    diagrams.TOO_LONG.clear()
    made = make(diagrams.T[language], diagrams.THEMES[theme])
    assert diagrams.TOO_LONG == []                                          # a text wider than its box
    assert (DOCS / "images" / language / f"{name}-{theme}.svg").read_text(encoding="utf-8") == made, "run python docs/diagrams.py"
    assert "localhost" not in made and "wsl" not in made.lower()            # nothing of one machine in a public diagram
