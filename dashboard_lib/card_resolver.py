"""
Card resolution for "add a new card" flows in the Editor page: given a
name (and optionally an exact set + collector number), find or create the
matching `cards` row.

Checks the local `cards` table first — most adds are cards already known
from another deck/lot in your database — and only falls back to a live
Scryfall lookup (reusing scripts/scryfall_lookup.py's client) when nothing
local matches. That live fallback needs the `requests` package and actual
network access; neither is required just to browse/edit data already in
your database, only to add a genuinely new card the dashboard hasn't seen
before.
"""
import datetime
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")


def _load_scryfall_module():
    if SCRIPTS_DIR not in sys.path:
        sys.path.insert(0, SCRIPTS_DIR)
    import scryfall_lookup  # requires `requests` — caller should catch ImportError
    return scryfall_lookup


def scryfall_available():
    try:
        _load_scryfall_module()
        return True
    except ImportError:
        return False


def find_local_card(conn, name=None, set_code=None, collector_number=None):
    """Look for a printing already present in the local `cards` table
    without touching the network. Returns a scryfall_id or None. An exact
    set+number match is preferred (unambiguous); a bare name match just
    returns whichever printing happens to be in the DB first."""
    if set_code and collector_number:
        row = conn.execute(
            "SELECT scryfall_id FROM cards WHERE LOWER(set_code)=LOWER(?) AND collector_number=?",
            (set_code.strip(), str(collector_number).strip()),
        ).fetchone()
        if row:
            return row[0]
    if name:
        row = conn.execute(
            "SELECT scryfall_id FROM cards WHERE LOWER(name)=LOWER(?) LIMIT 1",
            (name.strip(),),
        ).fetchone()
        if row:
            return row[0]
    return None


def _insert_card_row(conn, row):
    """Shared INSERT OR IGNORE for a normalized scryfall_lookup.to_card_row()
    dict — used by both resolve_or_fetch_card() (a single new printing) and
    fetch_additional_printings() (Prompt Pass 6, potentially several at
    once), so the column list only lives in one place. Does NOT commit —
    callers batch their own commit()."""
    conn.execute(
        """INSERT OR IGNORE INTO cards (
            scryfall_id, oracle_id, name, set_code, collector_number, type_line,
            mana_cost, cmc, color_identity, oracle_text, rarity, image_uri,
            is_basic_land, is_game_changer, game_changer_category, is_reserved, is_showcase, is_borderless,
            commander_legal, current_price_usd, current_price_usd_foil,
            price_updated_at, last_fetched_at
        ) VALUES (:scryfall_id, :oracle_id, :name, :set_code, :collector_number, :type_line,
                  :mana_cost, :cmc, :color_identity, :oracle_text, :rarity, :image_uri,
                  :is_basic_land, :is_game_changer, :game_changer_category, :is_reserved, :is_showcase, :is_borderless,
                  :commander_legal, :current_price_usd, :current_price_usd_foil,
                  :price_updated_at, :last_fetched_at)""",
        row,
    )


def resolve_or_fetch_card(conn, name=None, set_code=None, collector_number=None, client=None):
    """Returns (scryfall_id, was_newly_fetched, error). error is None on
    success. Checks locally first (no network needed); falls back to a
    live Scryfall lookup only if nothing local matches. Batch callers pass
    a shared `client` so request pacing/backoff spans the whole batch."""
    name = (name or "").strip() or None
    set_code = (set_code or "").strip() or None
    collector_number = (str(collector_number).strip() if collector_number not in (None, "") else None)

    if not name and not (set_code and collector_number):
        return None, False, "Enter a card name, or a set code + collector number."

    local = find_local_card(conn, name=name, set_code=set_code, collector_number=collector_number)
    if local:
        return local, False, None

    try:
        scryfall_lookup = _load_scryfall_module()
    except ImportError:
        return None, False, (
            "Not found in your local database, and the `requests` package isn't "
            "installed, so a live Scryfall lookup isn't possible. Run "
            "`pip install requests` to enable adding brand-new cards."
        )

    client = client or scryfall_lookup.ScryfallClient(verbose=False)
    if set_code and collector_number:
        data = client.get_by_set_number(set_code, collector_number)
    else:
        data = client.get_by_name(name)

    if not data:
        target = f"{set_code}/{collector_number}" if set_code and collector_number else name
        if client.last_error:
            return None, False, f"Scryfall lookup for '{target}' failed ({client.last_error}) — try again shortly."
        return None, False, (
            f"Couldn't resolve '{target}' on Scryfall — check the spelling/set code, "
            f"or that you have network access right now."
        )

    row = scryfall_lookup.to_card_row(data)
    today = datetime.date.today().isoformat()
    row["price_updated_at"] = today
    row["last_fetched_at"] = today

    _insert_card_row(conn, row)
    conn.commit()
    return row["scryfall_id"], True, None


def canonical_card_name(conn, typed):
    """(name, error) for a name typed into a reference list. Tries
    resolve_or_fetch_card first so the name is spelled the way Scryfall
    spells it; if that fails (offline, unknown), the typed name is kept and
    `error` says why, so the caller can still add it."""
    typed = (typed or "").strip()
    sid, _fetched, error = resolve_or_fetch_card(conn, name=typed)
    if sid:
        row = conn.execute("SELECT name FROM cards WHERE scryfall_id=?", (sid,)).fetchone()
        return row[0], None
    return typed, error


def fetch_missing_names(conn, names, progress_callback=None):
    """Fetch card data for names with no `cards` row. Network access, so
    only called from an explicit button. Returns (fetched, failed) name lists."""
    fetched, failed = [], []
    client = None
    try:
        client = _load_scryfall_module().ScryfallClient(verbose=False)  # one shared client
    except ImportError:
        pass  # resolve_or_fetch_card reports this per card
    for i, name in enumerate(names, start=1):
        sid, _new, error = resolve_or_fetch_card(conn, name=name, client=client)
        (failed if error or not sid else fetched).append(name)
        if progress_callback:
            progress_callback(i, len(names), name)
    return fetched, failed


def resolve_exact_printing(conn, set_code, collector_number):
    """Like resolve_or_fetch_card(), but for callers (e.g. order_import.py)
    that already know the exact printing they want and must NOT accept a
    substitute: resolve_or_fetch_card()'s name-only fallback would happily
    return a different printing of the same card name already in the local
    `cards` table (see find_local_card()'s docstring), which is wrong when
    a set code + collector number came from a source (a purchase order)
    that names one specific printing. This only ever returns that exact
    set+number's scryfall_id — a local exact match, or else a fresh
    Scryfall get_by_set_number() lookup — never a same-name substitute.

    Returns (scryfall_id, was_newly_fetched, error)."""
    set_code = (set_code or "").strip() or None
    collector_number = (str(collector_number).strip() if collector_number not in (None, "") else None)
    if not (set_code and collector_number):
        return None, False, "A set code and collector number are both required."

    local = find_local_card(conn, set_code=set_code, collector_number=collector_number)
    if local:
        return local, False, None

    try:
        scryfall_lookup = _load_scryfall_module()
    except ImportError:
        return None, False, (
            "Not found in your local database, and the `requests` package isn't "
            "installed, so a live Scryfall lookup isn't possible. Run "
            "`pip install requests` to enable adding brand-new cards."
        )

    client = scryfall_lookup.ScryfallClient(verbose=False)
    data = client.get_by_set_number(set_code, collector_number)
    if not data:
        return None, False, (
            f"Couldn't resolve '{set_code}/{collector_number}' on Scryfall — check the "
            f"set code, or that you have network access right now."
        )

    row = scryfall_lookup.to_card_row(data)
    today = datetime.date.today().isoformat()
    row["price_updated_at"] = today
    row["last_fetched_at"] = today

    _insert_card_row(conn, row)
    conn.commit()
    return row["scryfall_id"], True, None


def fetch_additional_printings(conn, name):
    """Prompt Pass 6 — powers the Collection tab's "look up more
    printings" button: queries Scryfall for EVERY printing of `name`
    (via ScryfallClient.get_all_printings(), unique=prints) and inserts
    any not already in the local `cards` table (existing rows are left
    untouched — INSERT OR IGNORE via _insert_card_row()). This is the one
    place in the dashboard that deliberately fetches more than "whatever's
    actually referenced" (scryfall_lookup.py's module docstring) — it's an
    explicit, user-initiated action for a card the user already confirmed
    they own/want, not a background bulk sync.

    Returns (added_count, error) — error is a message on failure (missing
    `requests`, or nothing found on Scryfall for this name), else None.
    added_count is 0 (not an error) if Scryfall has the card but every
    printing it returned was already known locally."""
    name = (name or "").strip()
    if not name:
        return 0, "Enter a card name first."

    try:
        scryfall_lookup = _load_scryfall_module()
    except ImportError:
        return 0, (
            "The `requests` package isn't installed, so a live Scryfall lookup "
            "isn't possible. Run `pip install requests` to enable this."
        )

    client = scryfall_lookup.ScryfallClient(verbose=False)
    results = client.get_all_printings(name)
    if not results:
        return 0, f"No printings found on Scryfall for '{name}'."

    today = datetime.date.today().isoformat()
    added = 0
    for data in results:
        row = scryfall_lookup.to_card_row(data)
        if not row:
            continue
        already_known = conn.execute(
            "SELECT 1 FROM cards WHERE scryfall_id=?", (row["scryfall_id"],)
        ).fetchone()
        if already_known:
            continue
        row["price_updated_at"] = today
        row["last_fetched_at"] = today
        _insert_card_row(conn, row)
        added += 1
    conn.commit()
    return added, None
