"""
Commander bracket reference data: the Game Changer subcategories and (see the
rules section below) what each bracket allows.

Everything here that names a *card* comes from Scryfall, not from this file:
`cards.is_game_changer` and `cards.game_changer_category` are copied from
Scryfall's `game_changer` / `game_changer_category` fields on every card fetch
and Card Data refresh, so the list follows Wizards' updates with no manual
upkeep. This module only holds what the API doesn't say: the display labels
for the category keys, and the bracket rules.

Pure Python, no Streamlit or database dependency.
"""

# Scryfall's `game_changer_category` value -> display label. The keys are
# Scryfall's own; the labels follow Wizards' Dec 14, 2026 bracket update. A
# key Scryfall adds later still displays (title-cased) via category_label().
GAME_CHANGER_CATEGORIES = {
    "disruption": "Disruption",
    "tutor": "Tutors",
    "advantage": "Resource Advantage",
    "fastmana": "Permanent Fast Mana",
    "combo": "Combo Pieces",
}

FAST_MANA_CATEGORY = "fastmana"


def category_label(category):
    """Display label for a stored Scryfall category key; "" when there is none
    (a card not yet refreshed since the column was added, or not a Game Changer)."""
    if not category or category != category:  # None, "" or a pandas NaN
        return ""
    return GAME_CHANGER_CATEGORIES.get(category, str(category).replace("_", " ").title())
