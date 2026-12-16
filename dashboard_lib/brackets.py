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
from dataclasses import dataclass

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


# ------------------------------------------------------------------
# Bracket rules
# ------------------------------------------------------------------
# What each Commander bracket allows, from Wizards' Dec 14, 2026 beta update
# (https://magic.wizards.com/en/news/announcements/commander-brackets-beta-update-december-14-2026).
# decks.bracket is the user's own 1-5 score (0/None = not set), so these are
# advisory: the advisor's guard turns them into warnings, never blocks.
#
# Not modelled: the "no mass land denial" rule (every bracket below 5) and the
# "no intent to take more than one extra turn" rule (brackets 1-3), since
# neither can be read off a card list reliably. Sol Ring is exempt from the
# fast-mana limits (it is in every deck) and is not a Game Changer anyway.


@dataclass(frozen=True)
class BracketRules:
    name: str
    game_changers: int | None        # most Game Changers allowed; None = no limit
    fast_mana_game_changers: int | None   # of those, most in the fast-mana category; None = no limit
    two_card_combos: bool            # False = a two-card combo is against the bracket


BRACKET_RULES = {
    1: BracketRules("Exhibition", 0, 0, False),
    2: BracketRules("Battlecruiser", 0, 0, False),
    3: BracketRules("Clash", 3, 0, False),
    4: BracketRules("High-Power", 6, 3, True),
    5: BracketRules("Unlimited", None, None, True),
}


def rules_for(bracket):
    """The BracketRules for a decks.bracket value, or None when it isn't set
    (0 / NULL) or isn't 1-5."""
    try:
        return BRACKET_RULES.get(int(bracket))
    except (TypeError, ValueError):
        return None


def bracket_label(bracket):
    """"3 · Clash" for a set bracket, "Not set" for 0/None, the bare number for anything else."""
    rules = rules_for(bracket)
    if rules:
        return f"{int(bracket)} · {rules.name}"
    return "Not set" if not bracket else str(bracket)


def rules_summary(bracket):
    """One line for the Deck Editor: "Clash: up to 3 Game Changers, no fast mana,
    no two-card combos". "" when the bracket isn't set."""
    r = rules_for(bracket)
    if not r:
        return ""
    if r.game_changers is None:
        gc = "no Game Changer limit"
    elif r.game_changers == 0:
        gc = "no Game Changers"
    else:
        gc = f"up to {r.game_changers} Game Changers"
    if r.fast_mana_game_changers is None or r.game_changers == 0:
        fast = ""
    elif r.fast_mana_game_changers == 0:
        fast = ", no fast mana"
    else:
        fast = f", at most {r.fast_mana_game_changers} of them fast mana"
    combos = "two-card combos allowed" if r.two_card_combos else "no two-card combos"
    return f"{r.name}: {gc}{fast}, {combos}"
