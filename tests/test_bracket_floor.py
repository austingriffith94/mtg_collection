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
