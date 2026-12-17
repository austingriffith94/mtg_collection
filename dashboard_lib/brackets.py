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


# ------------------------------------------------------------------
# What a deck's cards require
# ------------------------------------------------------------------
# The inverse of the rules above: given what's in the deck, the LOWEST bracket
# it can honestly be called. Contents only force a minimum, never a maximum
# (a deck with no Game Changers can still be a bracket 4 on power level), and
# can't tell 1 from 2 (identical rules), so the floor is a minimum only.


@dataclass(frozen=True)
class DeckCounts:
    """The facts the floor and the over-limit notices are computed from."""
    game_changers: int = 0
    fast_mana_game_changers: int = 0
    two_card_combos: int = 0
    combos_checked: bool = True   # False: never synced with Spellbook, so combos are unknown


def bracket_floor(counts):
    """(floor, reasons): the lowest bracket whose rules these cards fit, and why
    the next one down doesn't (empty when the deck fits bracket 1). Walks
    BRACKET_RULES, so a rule change moves the floor with it."""
    previous = []
    for number in sorted(BRACKET_RULES):
        issues = _issues(BRACKET_RULES[number], counts)
        if not issues:
            return number, previous
        previous = issues
    return max(BRACKET_RULES), previous


def _issues(rules, counts):
    """What in `counts` breaks `rules`, as short sentences."""
    out = []
    if rules.game_changers is not None and counts.game_changers > rules.game_changers:
        out.append(f"{counts.game_changers} Game Changer{'s' if counts.game_changers != 1 else ''} "
                   f"(limit {rules.game_changers})")
    if rules.fast_mana_game_changers is not None and counts.fast_mana_game_changers > rules.fast_mana_game_changers:
        out.append(f"{counts.fast_mana_game_changers} fast-mana Game Changer"
                   f"{'s' if counts.fast_mana_game_changers != 1 else ''} (limit {rules.fast_mana_game_changers})")
    if not rules.two_card_combos and counts.two_card_combos:
        out.append(f"{counts.two_card_combos} two-card combo{'s' if counts.two_card_combos != 1 else ''} "
                   "(none allowed)")
    return out


def bracket_issues(bracket, counts):
    """Sentences for what in the deck is over the limits of a SET bracket; []
    when it fits or the bracket isn't set."""
    rules = rules_for(bracket)
    return _issues(rules, counts) if rules else []


# ------------------------------------------------------------------
# What to tell the user
# ------------------------------------------------------------------
def floor_text(bracket, counts):
    """One sentence on the floor, for the Deck Editor and Decks page:
    "Floor from its cards: 4 · High-Power, because 1 fast-mana Game Changer
    (limit 0) doesn't fit bracket 3." Works whether or not a bracket is set;
    it is a suggestion, and says combos weren't counted when they're unknown."""
    floor, reasons = bracket_floor(counts)
    text = f"Floor from its cards: {bracket_label(floor)}"
    if reasons:
        text += f", because {'; '.join(reasons)} doesn't fit bracket {floor - 1}"
    text += "."
    if not counts.combos_checked:
        text += " Combos haven't been checked yet, so none are counted."
    return text


def over_limit_text(bracket, counts):
    """A warning sentence when a SET bracket is below what the deck's cards
    need; "" when it fits (or isn't set)."""
    issues = bracket_issues(bracket, counts)
    if not issues:
        return ""
    floor = bracket_floor(counts)[0]
    return (f"Over bracket {int(bracket)} ({rules_for(bracket).name}): {'; '.join(issues)}. "
            f"These cards need at least bracket {bracket_label(floor)}.")


def change_notes(before, after, bracket):
    """Notices for a deck whose contents changed from `before` to `after`
    (DeckCounts each): a new Game Changer, a fast-mana one, a combo, and the
    floor rising. [] when nothing relevant got worse. `bracket` only decides
    how the Game Changer note reads (against its limit when one is set)."""
    notes = []
    if after.game_changers > before.game_changers:
        rules = rules_for(bracket)
        note = f"Game Changers: {before.game_changers} → {after.game_changers}"
        if rules and rules.game_changers is not None:
            note += f" (bracket {int(bracket)} allows {rules.game_changers})"
        notes.append(note)
    if after.fast_mana_game_changers > before.fast_mana_game_changers:
        notes.append(f"Fast-mana Game Changers: {before.fast_mana_game_changers} → {after.fast_mana_game_changers}")
    if after.two_card_combos > before.two_card_combos:
        notes.append(f"Two-card combos: {before.two_card_combos} → {after.two_card_combos}")
    old_floor, new_floor = bracket_floor(before)[0], bracket_floor(after)[0]
    if new_floor > old_floor:
        notes.append(f"The deck's floor rose to bracket {bracket_label(new_floor)}")
    return notes
