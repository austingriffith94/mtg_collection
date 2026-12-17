"""
Builds one deck's printable sheets (.html) from the database: the deck sheet
and the pull sheet.

Both used to be built inside pages/2_Decks.py; they live here now because the
Downloads page is the only place they are offered. deck_printout does the
layout; this module only gathers its inputs (it uses the cached loaders, so
it needs Streamlit).

Building loads every panel's data and base64-encodes the deck's art, so
callers build it on demand, never on every rerun.
"""
import pandas as pd

from dashboard_lib import card_view as cv, deck_printout, formatting as fmt, loaders, spellbook
from dashboard_lib import queries as q


def build_pull_sheet_html(conn, deck_id):
    """The deck's pull sheet (a checklist grouped by where each card is, so
    one walk through the boxes collects everything), or None when there is
    nothing to pull: unknown deck, or every card already sleeved/bought."""
    plan = q.deck_sourcing_plan(conn, deck_id)
    if not plan or not plan["needed"]:
        return None
    if not sum(plan["counts"][b] for b in ("box", "unlocated", "other_deck")):
        return None
    meta = loaders.load_deck_meta(conn, deck_id)
    return deck_printout.build_pull_sheet_html(
        plan, accent_gradient=fmt.deck_accent_gradient(meta.get("color_identity")), meta=meta,
    )


def build_deck_sheet_html(conn, deck_id):
    """The deck's sheet as HTML text, or None when it has no mainboard cards."""
    cards_df = loaders.load_deck_cards_df(conn, deck_id)
    if cards_df.empty:
        return None

    meta = loaders.load_deck_meta(conn, deck_id)
    stats = loaders.load_deck_stats(conn, deck_id)
    value = loaders.load_deck_value(conn, deck_id)
    color_identity_raw = meta.get("color_identity")

    covers_df = loaders.load_decks_with_covers(conn)
    cover_rows = covers_df[covers_df["deck_id"] == deck_id]
    cover_row = cover_rows.iloc[0] if not cover_rows.empty else None

    commander_names = {n for n in (meta.get("commander"), meta.get("partner")) if n}
    priciest = (
        cards_df[~cards_df["name"].isin(commander_names)]
        .assign(current_price_usd=lambda d: pd.to_numeric(d["current_price_usd"], errors="coerce"))
        .dropna(subset=["current_price_usd"])
        .nlargest(3, "current_price_usd")
    )
    # embed=True: the sheet is a downloaded file, so its images must be
    # data: URIs, not app/static/ URLs that only resolve inside the app.
    showcase = [{"name": r["name"], "src": cv.card_image_src(r, embed=True)} for _, r in priciest.iterrows()]
    sheet_img_src = cv.deck_image_src(cover_row, embed=True) if cover_row is not None else None

    return deck_printout.build_deck_printout_html(
        meta, stats, value, cards_df, sheet_img_src,
        fmt.deck_color_identity_symbol_urls(color_identity_raw),
        fmt.deck_accent_gradient(color_identity_raw), fmt.deck_accent_hex(color_identity_raw),
        loaders.load_deck_rank_list(conn, deck_id, "win_conditions"),
        loaders.load_deck_rank_list(conn, deck_id, "strengths"),
        loaders.load_deck_rank_list(conn, deck_id, "weaknesses"),
        loaders.load_deck_themes(conn, deck_id),
        showcase,
        game_changers=[
            {"name": r["card_name"], "tag": r["category_label"]}
            for _, r in loaders.load_deck_game_changers(conn, deck_id).iterrows()
        ],
        mana_tags=loaders.load_deck_mana_tag_summary(conn, deck_id),
        reserved=[
            {"name": r["card_name"], "price": r["price"]}
            for _, r in loaders.load_deck_reserved_list_cards(conn, deck_id).iterrows()
        ],
        # Turn 0 panel. Only the "included" bucket is printed — the "almost"
        # (one card away) bucket is a deck-building tool, not something to
        # read out at the table. The stored newline columns are split here
        # so deck_printout stays free of this module's storage convention.
        #
        # combos=None (never checked against Spellbook) omits the panel
        # rather than showing a misleading "no combos found"; a deck that
        # HAS been checked gets the list (possibly empty).
        combos=(
            [
                {
                    "uses": spellbook.split_list(r["uses"]),
                    "produces": spellbook.split_list(r["produces"]),
                    "requires": spellbook.split_list(r["requires"]),
                    # clean_name() because an all-NULL column comes back
                    # from pandas as float64 NaN, which is truthy and would
                    # print "nan" on the sheet — see its docstring.
                    "bracket_tag": spellbook.clean_name(r["bracket_tag"]),
                    "mana_needed": spellbook.clean_name(r["mana_needed"]),
                }
                for _, r in loaders.load_deck_combos(conn, deck_id, "included").iterrows()
            ]
            if loaders.load_deck_combo_sync(conn, deck_id) else None
        ),
    )
