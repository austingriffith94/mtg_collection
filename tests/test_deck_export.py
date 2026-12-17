"""Bulk deck exports (dashboard_lib/deck_export.py): the mainboard and
shortlist CSVs, per-deck file naming, and the zip layout. The Downloads page
itself is covered in test_pages_smoke.py."""
import csv
import io
import zipfile

import pytest

from dashboard_lib import deck_export


def _rows(text):
    return list(csv.DictReader(io.StringIO(text)))


@pytest.fixture
def deck(conn, add_card):
    deck_id = conn.execute("INSERT INTO decks (name) VALUES ('Gisa')").lastrowid
    sol = add_card("Sol Ring", "c21", "263")
    arc = add_card("Arcane Signet", "cmd", "5")
    conn.execute("INSERT INTO deck_cards (deck_id, scryfall_id, quantity) VALUES (?,?,2)", (deck_id, sol))
    conn.execute("INSERT INTO deck_cards (deck_id, scryfall_id, quantity) VALUES (?,?,1)", (deck_id, arc))
    conn.commit()
    return deck_id


def test_mainboard_csv_has_one_row_per_printing_sorted_by_name(conn, deck):
    text = deck_export.mainboard_csv_text(conn, deck)
    assert text.splitlines()[0] == "Count,Name,Edition,Collector Number"
    assert _rows(text) == [
        {"Count": "1", "Name": "Arcane Signet", "Edition": "cmd", "Collector Number": "5"},
        {"Count": "2", "Name": "Sol Ring", "Edition": "c21", "Collector Number": "263"},
    ]


def test_empty_mainboard_is_just_the_header(conn):
    deck_id = conn.execute("INSERT INTO decks (name) VALUES ('Empty')").lastrowid
    assert deck_export.mainboard_csv_text(conn, deck_id).strip() == "Count,Name,Edition,Collector Number"


def test_shortlist_csv_lists_open_ideas_and_staged_swaps_only(conn, deck, add_card):
    mind = add_card("Mind Stone", "cmd", "9")
    sol = "Sol Ring-c21-263"
    conn.executemany(
        "INSERT INTO deck_changes (deck_id, status, add_scryfall_id, add_name, remove_scryfall_id, notes)"
        " VALUES (?,?,?,?,?,?)",
        [
            (deck, "idea", mind, "Mind Stone", None, "cheap rock"),
            (deck, "planned", mind, "Mind Stone", sol, None),
            (deck, "dropped", mind, "Mind Stone", None, None),   # resolved: not on the shortlist
            (deck, "idea", None, None, sol, None),               # pure removal: a cut, not a candidate
        ],
    )
    conn.commit()
    rows = _rows(deck_export.shortlist_csv_text(conn, deck))
    assert [(r["Name"], r["Status"], r["Replaces"], r["Notes"]) for r in rows] == [
        ("Mind Stone", "idea", "", "cheap rock"),
        ("Mind Stone", "planned", "Sol Ring", ""),
    ]
    assert rows[0]["Edition"] == "cmd" and rows[0]["Collector Number"] == "9"


def test_shortlist_row_without_a_printing_keeps_its_name(conn, deck):
    conn.execute("INSERT INTO deck_changes (deck_id, status, add_name) VALUES (?, 'idea', 'Cyclonic Rift')", (deck,))
    conn.commit()
    (row,) = _rows(deck_export.shortlist_csv_text(conn, deck))
    assert (row["Name"], row["Edition"], row["Collector Number"]) == ("Cyclonic Rift", "", "")


def test_deck_files_respects_the_chosen_types(conn, deck):
    assert set(deck_export.deck_files(conn, deck, "Gisa")) == {"Gisa - mainboard.csv", "Gisa - shortlist.csv"}
    assert set(deck_export.deck_files(conn, deck, "Gisa", want_mainboard=False, want_shortlist=False,
                                      sheet_html="<html/>")) == {"Gisa - deck sheet.html"}


def test_zip_has_one_folder_per_deck_and_keeps_duplicate_names_apart():
    data = deck_export.build_zip({
        "A/B": {"x.csv": "1"},       # unsafe characters are stripped from the folder name
        "AB": {"x.csv": "2"},        # sanitises to the same folder as the deck above
    })
    zf = zipfile.ZipFile(io.BytesIO(data))
    assert sorted(zf.namelist()) == ["AB (2)/x.csv", "AB/x.csv"]
    assert zf.read("AB/x.csv") == b"1"


def test_moxfield_text_file_is_optional_and_can_carry_the_shortlist(conn, deck, add_card):
    mind = add_card("Mind Stone", "cmd", "9")
    conn.execute("INSERT INTO deck_changes (deck_id, status, add_scryfall_id) VALUES (?, 'idea', ?)", (deck, mind))
    conn.commit()
    plain = deck_export.deck_files(conn, deck, "Gisa", False, False, moxfield=False)
    assert list(plain) == ["Gisa - moxfield.txt"]
    assert "// Maybeboard" not in plain["Gisa - moxfield.txt"]
    with_mb = deck_export.deck_files(conn, deck, "Gisa", False, False, moxfield=True)
    assert "// Maybeboard" in with_mb["Gisa - moxfield (with maybeboard).txt"]
    assert deck_export.deck_files(conn, deck, "Gisa", False, False) == {}      # moxfield=None: left out


def test_moxfield_text_skipped_for_an_empty_deck(conn):
    empty = conn.execute("INSERT INTO decks (name) VALUES ('Empty')").lastrowid
    assert deck_export.deck_files(conn, empty, "Empty", False, False, moxfield=False) == {}


def test_html_sheets_are_named_and_included_when_given(conn, deck):
    files = deck_export.deck_files(conn, deck, "Gisa", False, False, sheet_html="<a/>", pull_html="<b/>")
    assert files == {"Gisa - deck sheet.html": "<a/>", "Gisa - pull sheet.html": "<b/>"}
