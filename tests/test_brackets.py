"""Bracket rules (Dec 2026 update) in dashboard_lib/brackets.py and how the
advisor's context and guard apply them. Pure functions plus the same `deck`
fixtures test_advisor.py uses."""
import pytest

from dashboard_lib import brackets
from dashboard_lib.advisor import analysis, context, guard

from test_advisor import _add, _answer, _combo, _pool_card, deck  # noqa: F401  (fixture)


@pytest.mark.parametrize("bracket, gcs, fast, combos", [
    (1, 0, 0, False), (2, 0, 0, False), (3, 3, 0, False), (4, 6, 3, True), (5, None, None, True),
])
def test_rules_table(bracket, gcs, fast, combos):
    r = brackets.rules_for(bracket)
    assert (r.game_changers, r.fast_mana_game_changers, r.two_card_combos) == (gcs, fast, combos)


@pytest.mark.parametrize("value", [None, 0, 6, "x", float("nan")])
def test_unset_or_unknown_bracket_has_no_rules(value):
    assert brackets.rules_for(value) is None


def test_labels():
    assert brackets.bracket_label(3) == "3 · Clash"
    assert brackets.bracket_label(0) == brackets.bracket_label(None) == "Not set"
    assert brackets.category_label("fastmana") == "Permanent Fast Mana"
    assert brackets.category_label("newkey") == "Newkey"   # a category Scryfall adds later still shows
    assert brackets.category_label(None) == brackets.category_label(float("nan")) == ""


def test_bracket_three_now_bars_combos(conn, deck, add_card):
    _pool_card(conn, add_card, "Combo Piece", "Flying", cmc=9)
    for i in range(5):
        _pool_card(conn, add_card, f"Filler {i}", "Flying", cmc=1)
    _combo(conn, "a", "almost", ["Sol Ring", "Combo Piece"], "Combo Piece")
    for bracket, allowed in ((1, False), (2, False), (3, False), (4, True), (5, True), (None, True)):
        conn.execute("UPDATE decks SET bracket=? WHERE deck_id=1", (bracket,))
        conn.commit()
        ctx = context.build_deck_context(conn, 1, candidate_cap=2)
        assert ("Combo Piece" in ctx.candidate_names()) is allowed, bracket
        assert ("COMBOS ONE CANDIDATE AWAY" in analysis.build_prompt(ctx)) is allowed, bracket


def test_bracket_three_add_that_completes_a_combo_warns(conn, deck):
    _combo(conn, "a", "almost", ["Sol Ring", "Read the Bones"], "Read the Bones")
    conn.execute("UPDATE decks SET bracket=3 WHERE deck_id=1")
    conn.commit()
    item = guard.check_analysis(_answer(adds=[_add()]), context.build_deck_context(conn, 1)).items[0]
    assert "Completes a combo in a bracket 3 deck" in item.warnings[0]


def test_bracket_four_allows_six_game_changers_and_three_fast(conn, deck):
    conn.execute("UPDATE cards SET is_game_changer=1 WHERE name IN ('Sol Ring', 'Arcane Signet', 'Lightning Bolt')")
    conn.execute("UPDATE decks SET bracket=4 WHERE deck_id=1")
    conn.commit()
    ctx = context.build_deck_context(conn, 1)
    assert ctx.stats["game_changers"] == 3
    assert not guard.check_analysis(_answer(adds=[_add(replaces="Blood Crypt")]), ctx).items[0].warnings  # makes 4 of 6


def test_bracket_four_warns_past_six(conn, deck, add_card):
    for name in ("Extra One", "Extra Two"):
        sid = add_card(name)
        conn.execute("UPDATE cards SET oracle_text='Flying', type_line='Creature', color_identity='B' WHERE scryfall_id=?", (sid,))
        conn.execute("INSERT INTO deck_cards (deck_id, scryfall_id, quantity) VALUES (1, ?, 1)", (sid,))
    # Six of the seven deck cards are Game Changers; Read the Bones would be the seventh.
    conn.execute("UPDATE cards SET is_game_changer=1 WHERE name IN "
                 "('Rakdos', 'Sol Ring', 'Arcane Signet', 'Lightning Bolt', 'Blood Crypt', 'Extra One')")
    conn.execute("UPDATE cards SET is_game_changer=1 WHERE name='Read the Bones'")
    conn.execute("UPDATE decks SET bracket=4 WHERE deck_id=1")
    conn.commit()
    ctx = context.build_deck_context(conn, 1)
    assert ctx.stats["game_changers"] == 6
    item = guard.check_analysis(_answer(adds=[_add(replaces="Extra Two")]), ctx).items[0]
    assert "this makes 7, and bracket 4 allows 6" in item.warnings[0]


def test_fast_mana_game_changer_limits(conn, deck):
    # Read the Bones stands in for a fast-mana Game Changer candidate.
    conn.execute("UPDATE cards SET is_game_changer=1, game_changer_category='fastmana' WHERE name='Read the Bones'")
    for bracket, warns in ((3, True), (4, False), (None, False)):
        conn.execute("UPDATE decks SET bracket=? WHERE deck_id=1", (bracket,))
        conn.commit()
        ctx = context.build_deck_context(conn, 1)
        item = guard.check_analysis(_answer(adds=[_add()]), ctx).items[0]
        assert any("fast-mana Game Changer" in w for w in item.warnings) is warns, bracket


def test_fast_mana_count_is_a_computed_fact(conn, deck):
    conn.execute("UPDATE cards SET is_game_changer=1, game_changer_category='fastmana' WHERE name='Sol Ring'")
    conn.execute("UPDATE cards SET is_game_changer=1, game_changer_category='tutor' WHERE name='Arcane Signet'")
    conn.commit()
    ctx = context.build_deck_context(conn, 1)
    assert ctx.stats["game_changers"] == 2 and ctx.stats["fast_mana_game_changers"] == 1
    assert "Game Changer (fast mana)" in analysis.build_prompt(ctx)


@pytest.mark.parametrize("bracket, text", [
    (1, "Exhibition: no Game Changers, no two-card combos"),
    (3, "Clash: up to 3 Game Changers, no fast mana, no two-card combos"),
    (4, "High-Power: up to 6 Game Changers, at most 3 of them fast mana, two-card combos allowed"),
    (5, "Unlimited: no Game Changer limit, two-card combos allowed"),
    (0, ""),
])
def test_rules_summary(bracket, text):
    assert brackets.rules_summary(bracket) == text
