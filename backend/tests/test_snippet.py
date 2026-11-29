"""Snippet tests: pure text functions, no database. Run: python -I -m pytest backend/tests -q"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/, so `groundwork` imports under python -I
from groundwork.retrieval.snippet import WIDTH, best_chunks, make_snippet, terms  # noqa: E402

FILLER = "The weekly sync covered hiring plans and the office move. " * 12  # ~700 chars with no question words


def test_short_text_is_returned_whole_with_whitespace_collapsed():
    assert make_snippet("Roll back  with\n\nthe tool.", "how to roll back") == "Roll back with the tool."


def test_window_moves_to_the_question_words():
    answer = "To roll back perf-canary, run the deploy tool with the previous build id and page the on-call."
    s = make_snippet(FILLER + answer + " " + FILLER, "How do we roll back perf-canary?")
    assert "perf-canary" in s and "roll back" in s
    assert s.startswith("… ") and s.endswith(" …")  # cut at both ends


def test_length_and_word_edges():
    s = make_snippet(FILLER, "office move")
    body = s.removeprefix("… ").removesuffix(" …")
    assert len(body) <= WIDTH
    assert all(w in FILLER for w in body.split())  # no word cut in half


def test_no_matching_words_gives_the_start():
    s = make_snippet(FILLER, "kubernetes quota")
    assert s.startswith("The weekly sync") and s.endswith(" …")


def test_empty_text():
    assert make_snippet("", "anything") == ""


def test_terms_drop_stopwords_and_short_words():
    assert terms("How do we roll back perf-canary on v2?") == {"roll", "back", "perf-canary"}


def test_best_chunks_with_no_ids_skips_the_database():
    assert best_chunks(None, None, []) == {}
