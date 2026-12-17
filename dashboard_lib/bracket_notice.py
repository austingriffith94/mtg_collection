"""
Streamlit rendering of the bracket floor and over-limit notices, shared by the
Deck Editor and the Decks page (the printout deliberately has no floor).

The numbers and sentences come from brackets.py; this only decides how they
look. Counts are read fresh on every render (a few small queries), so they
follow every edit path (manual edits, the advisor, imports) with no hook in
each one.
"""
import streamlit as st

from . import brackets, queries as q


def render_bracket_status(conn, deck_id, bracket, notify_changes=False):
    """Show, under a deck's bracket: a warning when the bracket is below what
    its cards need, and a caption with the floor those cards imply (a
    suggestion, shown even when no bracket is set).

    With `notify_changes`, also raises a toast when the deck got worse since
    the last render in this session (a new Game Changer, fast mana, combo, or a
    higher floor). The previous counts live in session_state, so the first
    render of a deck says nothing."""
    counts = q.deck_bracket_counts(conn, deck_id)
    if notify_changes:
        key = f"bracket_counts_{deck_id}"
        before = st.session_state.get(key)
        if before is not None and before != counts:
            notes = brackets.change_notes(before, counts, bracket)
            if notes:
                st.toast("  \n".join(notes), icon="⚠️")
        st.session_state[key] = counts
    warning = brackets.over_limit_text(bracket, counts)
    if warning:
        st.warning(warning)
    st.caption(brackets.floor_text(bracket, counts))
