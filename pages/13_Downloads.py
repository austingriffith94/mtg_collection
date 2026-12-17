"""
Downloads — the one place every export in the app lives.

Two sections:

1. Decks (bulk). Pick which decks (all by default) and which files, press
   Build, and get one .zip with a folder per deck:
     - <deck> - mainboard.csv      (Count, Name, Edition, Collector Number)
     - <deck> - shortlist.csv      (same columns + Status, Replaces, Notes)
     - <deck> - moxfield.txt       (Moxfield paste format; optionally with the
                                    shortlist as a '// Maybeboard' section)
     - <deck> - deck sheet.html    (the one-page printable sheet)
     - <deck> - pull sheet.html    (checklist grouped by box; only for decks
                                    with something to pull)
   The zip is built only when asked: the deck sheets load every panel's data
   and embed the deck's art, far too slow to redo on every rerun. The built
   zip is kept in session state, keyed to the selection it was built for, so
   changing the selection hides a stale download instead of serving it.

2. Collection and buy list. Moxfield collection CSV (full, or owned and not in
   a deck) and the Workbench buy list as text. Their data is built only when
   the download is clicked (download_button's callable `data`), so opening this
   page never walks every lot.

These buttons used to be scattered over the Decks, Collection and Workbench
pages; they were removed from there so there is one place to look.

File building lives in dashboard_lib/deck_export.py (CSVs, text, zip),
dashboard_lib/deck_sheet.py (HTML sheets) and dashboard_lib/moxfield_export.py.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from dashboard_lib import db, deck_export, deck_sheet, loaders, moxfield_export, nav
from dashboard_lib import queries as q
from dashboard_lib import card_view as cv

cv.setup_page("Downloads · MTG Dashboard", "⬇️")

db.require_db()
conn = db.get_connection()

st.title("⬇️ Downloads")
db.refresh_data_button()

# ------------------------------------------------------------------
# Decks (bulk zip)
# ------------------------------------------------------------------
st.header("Decks")

decks_df = loaders.load_decks_df(conn)
if decks_df.empty:
    nav.render_empty_state("No decks yet.", "Deck_Editor", "✏️ Create one in the Deck Editor")
else:
    deck_names = dict(zip(decks_df["deck_id"], decks_df["name"]))
    scope = st.segmented_control(
        "Which decks?", ["All decks", "Choose decks"], key="downloads_scope", default="All decks",
    ) or "All decks"
    if scope == "All decks":
        chosen_ids = list(deck_names)
    else:
        chosen_ids = st.multiselect(
            "Decks", list(deck_names), format_func=deck_names.get, key="downloads_decks",
            placeholder="Pick one or more decks",
        )

    want_mainboard = st.checkbox("Mainboard CSV", value=True, key="downloads_mainboard")
    want_shortlist = st.checkbox(
        "Shortlist CSV", value=True, key="downloads_shortlist",
        help="Open ideas and staged swaps, with what each one replaces.",
    )
    want_moxfield = st.checkbox(
        "Moxfield text (.txt)", value=False, key="downloads_moxfield",
        help="The deck in Moxfield's paste format, ready to import there.",
    )
    moxfield_with_shortlist = st.checkbox(
        "Include the shortlist as a '// Maybeboard' section", value=False,
        key="downloads_moxfield_shortlist", disabled=not want_moxfield,
    )
    want_sheet = st.checkbox(
        "Printable deck sheet (.html)", value=True, key="downloads_sheet",
        help="The one-page sheet with stats, charts, art and the full decklist. "
             "Slowest part: it builds every panel and embeds the art.",
    )
    want_pull = st.checkbox(
        "Printable pull sheet (.html)", value=False, key="downloads_pull",
        help="A checklist grouped by where each card is, so one walk through the boxes "
             "collects everything. Left out for a deck with nothing to pull.",
    )

    # The selection a built zip belongs to; a different selection means a stale zip.
    selection = (
        tuple(sorted(chosen_ids)), want_mainboard, want_shortlist,
        want_moxfield, want_moxfield and moxfield_with_shortlist, want_sheet, want_pull,
    )
    nothing_picked = not chosen_ids or not any(
        (want_mainboard, want_shortlist, want_moxfield, want_sheet, want_pull)
    )

    if nothing_picked:
        st.caption("Pick at least one deck and one file type.")
    elif st.button("📦 Build download", type="primary", key="downloads_build"):
        per_deck = {}
        progress = st.progress(0.0, text="Building…")
        for i, deck_id in enumerate(chosen_ids):
            name = deck_names[deck_id]
            progress.progress(i / len(chosen_ids), text=f"Building {name}…")
            per_deck[name] = deck_export.deck_files(
                conn, deck_id, name, want_mainboard, want_shortlist,
                moxfield=(moxfield_with_shortlist if want_moxfield else None),
                sheet_html=deck_sheet.build_deck_sheet_html(conn, deck_id) if want_sheet else None,
                pull_html=deck_sheet.build_pull_sheet_html(conn, deck_id) if want_pull else None,
            )
        progress.empty()
        st.session_state["downloads_built"] = {
            "selection": selection,
            "zip": deck_export.build_zip(per_deck),
            "decks": len(per_deck),
            "files": sum(len(f) for f in per_deck.values()),
        }

    built = st.session_state.get("downloads_built")
    if built and built["selection"] == selection and not nothing_picked:
        st.success(f"Ready: {built['files']} file(s) across {built['decks']} deck(s).")
        st.download_button(
            "⬇️ Download .zip", data=built["zip"], file_name="mtg_decks.zip",
            mime="application/zip", key="downloads_zip",
        )

# ------------------------------------------------------------------
# Collection CSV and buy list
# ------------------------------------------------------------------
st.header("Collection and buy list")

st.markdown(
    "**📋 Collection CSV for Moxfield**",
    help=(
        "Moxfield-compatible collection CSV — one row per printing + foil combination "
        "(quantities summed across any lots sharing that exact printing). 'Owned NOT in a "
        "deck' only includes printings with zero copies used in any deck's mainboard; "
        "Tradelist Count is 0 for anything run in a deck either way."
    ),
)
col_full, col_free = st.columns(2)
col_full.download_button(
    "⬇️ Full collection (.csv)",
    data=lambda: moxfield_export.export_collection_csv_text(conn, only_not_in_deck=False),
    file_name="moxfield_collection_full.csv", mime="text/csv",
    key="downloads_collection_full", on_click="ignore",
)
col_free.download_button(
    "⬇️ Owned, not in a deck (.csv)",
    data=lambda: moxfield_export.export_collection_csv_text(conn, only_not_in_deck=True),
    file_name="moxfield_collection_not_in_deck.csv", mime="text/csv",
    key="downloads_collection_free", on_click="ignore",
)

st.markdown(
    "**🛒 Buy list**",
    help="The Workbench's cross-deck shopping list: cards decks need, then ideas, priced once each.",
)
st.download_button(
    "⬇️ Buy list (.txt)",
    data=lambda: moxfield_export.export_buy_list_text(q.buy_list(conn, contention=q.contention_table(conn))),
    file_name="buy_list.txt", mime="text/plain",
    key="downloads_buy_list", on_click="ignore",
)
