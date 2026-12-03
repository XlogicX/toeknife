"""Match labels must fit their span exactly, at every width."""
import random

import pytest

from toeknife.tui.render import glyph, match_label


@pytest.mark.parametrize("length", range(3, 40))
@pytest.mark.parametrize("distance", [1, 9, 35, 258, 4521, 32768])
def test_label_always_fills_its_span_exactly(length, distance):
    out = match_label(length, distance, length)
    assert len(out) == length, f"{out!r} is {len(out)} cells, span is {length}"


def test_label_never_puts_an_arrow_against_a_digit():
    """The whole point of the tiering: a solid cap flush against a digit is
    unreadable, so caps only appear when a separator fits on each side."""
    rng = random.Random(0)
    for _ in range(2000):
        length = rng.randrange(3, 259)
        distance = rng.randrange(1, 32769)
        out = match_label(length, distance, length)
        for cap, neighbour in (("◀", 1), ("▶", -2)):
            if out.startswith(cap) or out.endswith(cap):
                idx = 1 if cap == "◀" else len(out) - 2
                assert out[idx] == "─", f"{out!r} has {cap} flush against {out[idx]!r}"


def test_label_degrades_predictably():
    # roomy: caps, dashes, full pair
    assert match_label(6, 35, 12) == "◀───6,35───▶"
    # tight: full pair survives, caps go
    assert match_label(6, 35, 6) == "─6,35─"
    assert match_label(6, 35, 4) == "6,35"
    # too narrow for the pair: the distance is what is worth keeping, since the
    # length is already on screen as the width of the span
    assert match_label(3, 4521, 5) == "←4521"
    assert match_label(3, 4521, 4) == "4521"
    assert match_label(3, 4521, 3) == "───"


def test_a_comma_always_means_length_distance():
    """The disambiguation rule the help text promises."""
    for length in range(3, 60):
        for distance in (1, 35, 4521, 32768):
            out = match_label(length, distance, length)
            if "," in out:
                assert out.strip("◀▶─") == f"{length},{distance}"
            elif out.strip("◀▶─←"):
                assert out.strip("◀▶─←") == str(distance)


def test_control_bytes_get_one_cell_glyphs():
    for v in range(256):
        assert len(glyph(v)) == 1
    assert glyph(None) == "░"
    assert glyph(0x00) == "␀"
    assert glyph(0x0A) == "␊"
    assert glyph(0x7F) == "␡"
    assert glyph(ord("A")) == "A"


# ---- byte glyphs: plain and CP437 ------------------------------------------

@pytest.fixture
def glyph_mode():
    """Glyph mode is process-wide; put it back whatever the test did."""
    from toeknife.tui import render
    before = render.GLYPHS["mode"]
    yield render
    render.set_glyphs(before)


def test_plain_mode_draws_control_pictures_and_one_dot(glyph_mode):
    glyph_mode.set_glyphs("plain")
    assert glyph(0x41) == "A"
    assert glyph(0x00) == "␀" and glyph(0x1F) == "␟" and glyph(0x7F) == "␡"
    assert {glyph(v) for v in range(0x80, 0x100)} == {"·"}
    assert glyph(None) == "░" and glyph_mode.unassigned_glyph() == "▒"


def test_cp437_gives_every_byte_one_cell_and_a_glyph_of_its_own(glyph_mode):
    from rich.cells import cell_len
    glyph_mode.set_glyphs("cp437")
    drawn = [glyph(v) for v in range(256)]
    assert all(cell_len(g) == 1 for g in drawn)
    assert len(set(drawn)) == 256
    assert drawn[0x01] == "☺" and drawn[0xB0] == "░" and drawn[0xFF] == "¤"
    assert drawn[0x41] == "A" and drawn[0x20] == " "


def test_cp437_holes_wear_glyphs_cp437_does_not_have(glyph_mode):
    """CP437 draws 0xB0 and 0xB1 as ░ and ▒, the plain mode's hole glyphs, so
    a known byte must never look like a hole in that mode."""
    glyph_mode.set_glyphs("cp437")
    drawn = {glyph(v) for v in range(256)}
    hole, unassigned = glyph(None), glyph_mode.unassigned_glyph()
    assert hole == "◌" and unassigned == "◍"
    assert hole not in drawn and unassigned not in drawn


def test_an_unknown_glyph_mode_is_refused(glyph_mode):
    with pytest.raises(ValueError):
        glyph_mode.set_glyphs("ebcdic")
