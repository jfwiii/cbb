"""The Methodology page has to match the code (tools/methodology.py)."""
import dataclasses

from pipeline import ratings, watch
from tools import methodology as m


def test_every_entry_and_file_is_covered():
    assert m.coverage() == []


def test_numbers_match_the_code():
    assert m.numbers() == []


def test_entries_were_reread_after_the_last_change():
    assert m.reread() == {}, "reread these against the change, then: python -m tools.methodology reviewed \"<entry>\""


def test_a_changed_setting_is_caught(monkeypatch):
    monkeypatch.setattr(watch, "W_CQ", 0.40)
    assert any("Quality 40%" in p for p in m.numbers()) and any("glossary" in p for p in m.numbers())
    monkeypatch.undo()
    old = ratings.Params
    monkeypatch.setattr(ratings, "Params", lambda: dataclasses.replace(old(), prior_keep=0.6, half_life_days=75))
    assert any("60%" in p for p in m.numbers()) and any("older games" in p for p in m.numbers())


def test_comments_do_not_count_as_changes(tmp_path):
    f = tmp_path / "a.py"
    f.write_text('"""Doc."""\nX = 1   # one\n\ndef f(a):\n    """Doc."""\n    return a + X\n')
    before, only = m._python(f, []), m._python(f, ["f"])
    f.write_text('"""New doc."""\nX = 1\ndef f(a):\n    # why\n    return a + X\n')
    assert m._python(f, []) == before
    f.write_text('X = 2\ndef f(a):\n    return a + X\n')
    assert m._python(f, []) != before and m._python(f, ["f"]) == only


def test_entry_text():
    e = m.entries()
    assert "Lock 99% or more" in e["Tournament odds"] and "className" not in " ".join(e.values())
