"""Game Changer subcategory (Dec 2026 bracket update): cards.game_changer_category.

Covers the Scryfall parser (the category only counts while the card is flagged),
the new-card INSERT, the Card Data refresh (stores the category, reports cards
that dropped off the list), and the additive upgrade of an older database.
Offline: no network, the Scryfall client is faked."""
import os
import sqlite3
import sys

import pytest

from dashboard_lib import card_resolver, queries as q, refresh

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import scryfall_lookup  # noqa: E402


def _scryfall(sid="sid-1", **extra):
    """Smallest payload to_card_row() accepts, plus any Scryfall fields under test."""
    return {"id": sid, "oracle_id": "o-1", "name": "Test Card", "set": "tst",
            "collector_number": "1", "type_line": "Artifact", "prices": {}, **extra}


@pytest.mark.parametrize("extra, flag, category", [
    ({"game_changer": True, "game_changer_category": "fastmana"}, 1, "fastmana"),
    ({"game_changer": True}, 1, None),                                  # flagged, no category yet
    ({"game_changer": False, "game_changer_category": "tutor"}, 0, None),  # stale category is ignored
    ({}, 0, None),
])
def test_parser_category(extra, flag, category):
    row = scryfall_lookup.to_card_row(_scryfall(**extra))
    assert (row["is_game_changer"], row["game_changer_category"]) == (flag, category)


def test_new_card_insert_stores_category(conn):
    row = scryfall_lookup.to_card_row(_scryfall(game_changer=True, game_changer_category="combo"))
    row["price_updated_at"] = row["last_fetched_at"] = "2026-12-16"
    card_resolver._insert_card_row(conn, row)
    assert conn.execute("SELECT game_changer_category FROM cards").fetchone()[0] == "combo"


def _refresh_with(monkeypatch, conn, payload_by_sid):
    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def get_by_id(self, scryfall_id):
            return payload_by_sid[scryfall_id]

    class FakeModule:
        ScryfallClient = FakeClient
        to_card_row = staticmethod(scryfall_lookup.to_card_row)

    monkeypatch.setattr(refresh, "_load_scryfall_module", lambda: FakeModule)
    return refresh.refresh_all_cards(conn)


def test_refresh_stores_category_and_reports_changes(conn, add_card, monkeypatch):
    gained = add_card("Mana Drain")
    lost = add_card("Consecrated Sphinx")
    conn.execute("UPDATE cards SET is_game_changer=1 WHERE scryfall_id=?", (lost,))
    summary = _refresh_with(monkeypatch, conn, {
        gained: _scryfall(sid=gained, game_changer=True, game_changer_category="advantage"),
        lost: _scryfall(sid=lost),
    })
    got = dict(conn.execute("SELECT name, game_changer_category FROM cards").fetchall())
    assert got == {"Mana Drain": "advantage", "Consecrated Sphinx": None}
    assert summary["newly_game_changer"] == ["Mana Drain"]
    assert summary["removed_game_changer"] == ["Consecrated Sphinx"]


def test_older_database_gains_the_column():
    old = sqlite3.connect(":memory:")
    old.execute("CREATE TABLE cards (scryfall_id TEXT PRIMARY KEY)")
    ddl = next(d for t, c, d in q._SCHEMA_UPGRADES if (t, c) == ("cards", "game_changer_category"))
    old.execute(ddl)
    assert old.execute("SELECT game_changer_category FROM cards").fetchone() is None
    old.close()


def test_fresh_schema_has_the_column(conn):
    assert "game_changer_category" in {r[1] for r in conn.execute("PRAGMA table_info(cards)")}


def test_old_deck_game_changers_view_is_replaced(conn):
    conn.execute("DROP VIEW deck_game_changers")
    conn.execute("CREATE VIEW deck_game_changers AS SELECT 1 AS deck_id, 'x' AS card_name, "
                 "1 AS scryfall_flag, 'Combo' AS custom_tag")
    q.ensure_schema(conn)
    assert [r[1] for r in conn.execute("PRAGMA table_info(deck_game_changers)")] == ["deck_id", "card_name", "category"]
    q.ensure_schema(conn)  # idempotent: a current view is left alone


def test_retired_manual_tag_tables_are_dropped(conn):
    conn.execute("CREATE TABLE game_changer_tags (card_name TEXT, tag TEXT)")
    conn.execute("CREATE TABLE game_changer_category_catalog (category TEXT)")
    q.ensure_schema(conn)
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert not names & {"game_changer_tags", "game_changer_category_catalog"}
    q.ensure_schema(conn)  # idempotent


def test_deck_game_changers_lists_flagged_cards_with_labels(conn, add_card):
    drain, plain = add_card("Mana Drain"), add_card("Counterspell")
    conn.execute("UPDATE cards SET is_game_changer=1, game_changer_category='advantage' WHERE scryfall_id=?", (drain,))
    conn.execute("INSERT INTO decks (deck_id, name) VALUES (1, 'D')")
    for sid in (drain, plain):
        conn.execute("INSERT INTO deck_cards (deck_id, scryfall_id, quantity) VALUES (1, ?, 1)", (sid,))
    df = q.deck_game_changers(conn, 1)
    assert df[["card_name", "category", "category_label"]].values.tolist() == [
        ["Mana Drain", "advantage", "Resource Advantage"]]
