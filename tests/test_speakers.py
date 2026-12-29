import pytest

from brainforge.speakers import align, publisher_turns


def test_precise_span_with_multiple_speakers():
    a = "One two three four five six seven eight nine ten"
    b = "Another unique set of words that belongs to a second person"
    text = f"Unknown introduction. {a}. >> {b}! Unidentified."
    matches = list(align([text], [("A", a), ("B", b)]))
    assert [(m["speaker"], text[m["start"]:m["end"]]) for m in matches] == [
        ("A", a), ("B", b)]


def test_ignore_ambiguous_short_and_interrupted_speech():
    a = "a b c d e f g h i j k"
    assert not list(align([a], [("A", a), ("B", a)]))
    assert not list(align(["a b c d e"], [("A", a)]))
    assert not list(align([a.replace("f", ">> f")], [("A", a)]))
    assert not list(align([a], [("A", a[:10]), ("B", a[10:])]))


def test_publishers():
    page = 'video_id<p><strong>Jensen Huang</strong></p><p>One &amp; two</p>'
    assert list(publisher_turns(page, "video_id", "dwarkesh")) == [("Jensen Huang", "One & two")]
    lex = ('video_id<div class="ts-segment"><span class="ts-name">Lex Fridman</span>'
           '<span class="ts-text">Question</span></div>')
    assert list(publisher_turns(lex, "video_id", "lex")) == [("Lex Fridman", "Question")]
    with pytest.raises(ValueError):
        list(publisher_turns(lex, "wrong", "lex"))
