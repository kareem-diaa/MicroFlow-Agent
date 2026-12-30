"""The look and the words: contrast, both languages, and safe HTML. No browser needed."""
import re
import string
import tomllib
from pathlib import Path

import pytest

from frontend import design
from frontend.words import WORDS, Words

ROOT = Path(__file__).resolve().parent.parent
THEME = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
STATUSES = ("sent_to_sandbox_outbox", "rejected_by_owner", "rejected_by_advisor", "submitted_approved", "submitted_declined")
EMOJI = re.compile("[\u2190-\u21ff\u2600-\u27bf\u2b00-\u2bff\U0001f000-\U0001faff]")


def contrast(a: str, b: str) -> float:
    def light(h: str) -> float:
        parts = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, bl = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    hi, lo = sorted((light(a), light(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_colours_meet_wcag_aa(mode):
    t = THEME[mode]
    for ground in (t["backgroundColor"], t["secondaryBackgroundColor"]):
        assert contrast(t["textColor"], ground) >= 7 and contrast(t["linkColor"], ground) >= 4.5
    assert contrast("#FFFFFF", t["primaryColor"]) >= 4.5 and contrast("#FFFFFF", design.RIVER) >= 4.5
    for mark in (design.WATER, design.DRY, design.FALLBACK):
        assert contrast(mark, t["backgroundColor"]) >= 3


def test_both_languages_hold_the_same_facts():
    def fields(text: str) -> set:
        return {name for _, name, _, _ in string.Formatter().parse(text) if name}
    for key, (ar, en) in WORDS.items():
        assert fields(ar) == fields(en) or not en, key
        assert re.search("[\u0600-\u06ff]", ar) and not re.search("[\u0600-\u06ff]", en), key


def test_every_decision_has_plain_words():
    for status in STATUSES:
        assert "_" not in WORDS[status][0] + WORDS[status][1]


def test_amounts_and_dates():
    ar, en = Words("ar"), Words("en")
    assert en.money(-84289.2) == "EGP\u00a0−84,289" and "84,289" in ar.money(-84289.2) and ar.money("10k-100k") == "10k-100k"
    assert en.day("2026-11-09") == "9 November 2026" and ar.day("2026-11-09") == "9 نوفمبر 2026" and en.day_before("2026-10-19") == "18 October 2026"


def test_text_from_files_cannot_add_html():
    bad = "<img src=x onerror=alert(1)>'\"\nnext"
    for made in (design.title(bad), design.rows([(bad, bad)]), design.message(bad), design.level_chart([1.0], [bad], 1.0, bad)):
        assert "<img" not in made and "\n" not in made


def test_level_chart_handles_every_balance():
    for balances in ([0.0] * 13, [-5.0] * 13, [-9e9, 1.0], [1.0]):
        made = design.level_chart(balances, ["d"] * len(balances), 0.0, "s")
        assert made.count("mf-num") == len(balances) and "nan" not in made and "inf" not in made and "height:-" not in made


def test_no_emoji_as_icons():
    for file in (ROOT / "frontend").glob("*.py"):
        assert not EMOJI.search(file.read_text(encoding="utf-8")), file.name
