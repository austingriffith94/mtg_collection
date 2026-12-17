"""Bracket floor: the lowest bracket a deck's cards allow (brackets.bracket_floor),
the over-limit sentences for a set bracket (bracket_issues), and the query that
gathers a deck's counts (queries.deck_bracket_counts). Offline."""
import pytest

from dashboard_lib import brackets, queries as q
from dashboard_lib.brackets import DeckCounts


@pytest.mark.parametrize("counts, floor", [
    (DeckCounts(), 1),
    (DeckCounts(game_changers=1), 3),
    (DeckCounts(game_changers=3), 3),
    (DeckCounts(game_changers=4), 4),
    (DeckCounts(game_changers=1, fast_mana_game_changers=1), 4),
    (DeckCounts(game_changers=3, fast_mana_game_changers=3), 4),
    (DeckCounts(two_card_combos=1), 4),
    (DeckCounts(game_changers=7), 5),
    (DeckCounts(game_changers=6, fast_mana_game_changers=4), 5),
])
def test_floor(counts, floor):
    assert brackets.bracket_floor(counts)[0] == floor


def test_floor_reasons_explain_why_not_lower():
    assert brackets.bracket_floor(DeckCounts())[1] == []
    assert brackets.bracket_floor(DeckCounts(game_changers=2))[1] == ["2 Game Changers (limit 0)"]
    _, why = brackets.bracket_floor(DeckCounts(game_changers=3, fast_mana_game_changers=1))
    assert why == ["1 fast-mana Game Changer (limit 0)"]
    assert brackets.bracket_floor(DeckCounts(two_card_combos=2))[1] == ["2 two-card combos (none allowed)"]


def test_issues_for_a_set_bracket():
    counts = DeckCounts(game_changers=4, fast_mana_game_changers=1, two_card_combos=1)
    assert brackets.bracket_issues(3, counts) == [
        "4 Game Changers (limit 3)", "1 fast-mana Game Changer (limit 0)", "1 two-card combo (none allowed)"]
    assert brackets.bracket_issues(4, counts) == []
    assert brackets.bracket_issues(0, counts) == []      # not set: nothing to compare against
    assert brackets.bracket_issues(None, counts) == []


def _two_card_combo(conn, deck_id, combo_id, uses):
    conn.execute(
        "INSERT INTO deck_combos (deck_id, combo_id, category, uses) VALUES (?, ?, 'included', ?)",
        (deck_id, combo_id, uses))


def test_counts_from_a_deck(conn, add_card):
    drain, mox, plain = add_card("Mana Drain"), add_card("Mox Opal"), add_card("Counterspell")
    conn.execute("UPDATE cards SET is_game_changer=1, game_changer_category='advantage' WHERE scryfall_id=?", (drain,))
    conn.execute("UPDATE cards SET is_game_changer=1, game_changer_category='fastmana' WHERE scryfall_id=?", (mox,))
    conn.execute("INSERT INTO decks (deck_id, name) VALUES (1, 'D')")
    for sid in (drain, mox, plain):
        conn.execute("INSERT INTO deck_cards (deck_id, scryfall_id, quantity) VALUES (1, ?, 1)", (sid,))
    got = q.deck_bracket_counts(conn, 1)
    assert (got.game_changers, got.fast_mana_game_changers) == (2, 1)
    assert got.combos_checked is False                    # never synced: combos unknown, not "none"
    assert got.two_card_combos == 0


def test_counts_only_two_card_combos(conn):
    conn.execute("INSERT INTO decks (deck_id, name) VALUES (1, 'D')")
    _two_card_combo(conn, 1, "a", "Card A\nCard B")
    _two_card_combo(conn, 1, "b", "Card A\nCard B\nCard C")   # three cards: not barred
    conn.execute("INSERT INTO deck_combo_sync (deck_id, fetched_at) VALUES (1, '2026-12-16')")
    got = q.deck_bracket_counts(conn, 1)
    assert got.two_card_combos == 1 and got.combos_checked is True


def test_floor_text():
    assert brackets.floor_text(0, DeckCounts()) == "Floor from its cards: 1 · Exhibition."
    text = brackets.floor_text(0, DeckCounts(game_changers=3, fast_mana_game_changers=1, combos_checked=False))
    assert "4 · High-Power, because 1 fast-mana Game Changer (limit 0) doesn't fit bracket 3." in text
    assert "Combos haven't been checked" in text


def test_over_limit_text():
    counts = DeckCounts(game_changers=4)
    assert brackets.over_limit_text(0, counts) == ""
    assert brackets.over_limit_text(4, counts) == ""
    msg = brackets.over_limit_text(3, counts)
    assert msg.startswith("Over bracket 3 (Clash): 4 Game Changers (limit 3).")
    assert "at least bracket 4 · High-Power" in msg


def test_change_notes():
    one, two = DeckCounts(game_changers=1), DeckCounts(game_changers=4)
    assert brackets.change_notes(one, one, 3) == []
    assert brackets.change_notes(two, one, 3) == []                     # getting better says nothing
    assert brackets.change_notes(one, two, 3) == [
        "Game Changers: 1 → 4 (bracket 3 allows 3)", "The deck's floor rose to bracket 4 · High-Power"]
    assert brackets.change_notes(one, two, 0)[0] == "Game Changers: 1 → 4"
    fast = DeckCounts(game_changers=2, fast_mana_game_changers=1)
    assert "Fast-mana Game Changers: 0 → 1" in brackets.change_notes(DeckCounts(game_changers=2), fast, 4)


def _status_app():
    """AppTest body: the shared widget against an in-memory deck whose Game
    Changer count the test changes between runs."""
    import sqlite3
    import streamlit as st
    from dashboard_lib import bracket_notice, queries
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript(open("schema.sql", encoding="utf-8").read())
    queries.ensure_schema(c)
    c.execute("INSERT INTO decks (deck_id, name) VALUES (1, 'D')")
    n = st.session_state.get("gc_n", 0)
    for i in range(n):
        c.execute("INSERT INTO cards (scryfall_id, oracle_id, name, set_code, collector_number, is_game_changer) VALUES (?, ?, ?, 'tst', '1', 1)",
                  (f"s{i}", f"o{i}", f"Card {i}"))
        c.execute("INSERT INTO deck_cards (deck_id, scryfall_id, quantity) VALUES (1, ?, 1)", (f"s{i}",))
    bracket_notice.render_bracket_status(c, 1, st.session_state.get("bracket", 3), notify_changes=True)


def test_widget_warns_when_over_limit_and_toasts_on_a_new_game_changer():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_status_app)
    at.session_state["gc_n"] = 3
    at.run()
    assert not at.exception and not at.warning                   # 3 fits bracket 3
    assert "Floor from its cards: 3 · Clash" in at.caption[0].value
    assert not at.toast                                          # first render says nothing
    at.session_state["gc_n"] = 4
    at.run()
    assert "Over bracket 3 (Clash): 4 Game Changers (limit 3)" in at.warning[0].value
    assert at.toast and "Game Changers: 3 → 4" in at.toast[0].value
