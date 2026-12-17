"""
Scryfall lookup helper — lazy fetch-and-cache.

Only fetches printings actually referenced by the collection, decklists,
or maybeboards (never bulk-downloads the full Scryfall catalog).

Two lookup paths:
  - get_by_set_number(set_code, collector_number): exact printing lookup,
    used when you already know the printing.
  - get_by_name(name): used for cards that don't have a pinned
    printing. Falls back exact -> fuzzy, and handles
    MDFC names ("A // B") by trying the front face if the full name misses.

Respects Scryfall's rate-limit guidance (~50-100ms between requests).
Requires network access and the `requests` package — run this on your
own machine, not in a sandboxed environment.
"""
import logging
import time
import sys
import requests

logger = logging.getLogger(__name__)

SCRYFALL_API = "https://api.scryfall.com"
RATE_LIMIT_SECONDS = 0.15  # Scryfall asks for 50-100ms between calls; a bit of headroom
MAX_RETRIES = 4            # extra attempts after a 429
BACKOFF_BASE_SECONDS = 2.0  # 2s, 4s, 8s, 16s when no Retry-After header


class ScryfallClient:
    def __init__(self, session=None, verbose=True):
        self.session = session or requests.Session()
        self.session.headers.update({
            "User-Agent": "MTGCollectionDashboard/1.0 (personal use)",
            "Accept": "application/json",
        })
        self.verbose = verbose
        self._miss_log = []  # collects (query, reason) for anything unresolved
        self._last_request_at = 0.0
        self.last_error = None  # set by _get() on network/HTTP failure (not on 404)

    def _get(self, url, params=None):
        """GET + JSON. Returns None for a genuine 404 (card doesn't exist)
        and ALSO None for errors, but errors set self.last_error so callers
        (get_by_name) can tell "not found" from "couldn't ask" and avoid
        firing fallback queries at a server that is throttling us."""
        self.last_error = None
        resp = None
        for attempt in range(MAX_RETRIES + 1):
            # Space every request out from the previous one, measured from
            # request START, so slow responses don't make us faster.
            wait = self._last_request_at + RATE_LIMIT_SECONDS - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last_request_at = time.monotonic()
            try:
                resp = self.session.get(url, params=params, timeout=15)
            except requests.RequestException as e:
                logger.warning("Scryfall request failed: %s (%s)", url, e)
                self._miss_log.append((url, f"network error: {e}"))
                self.last_error = "network"
                return None
            if resp.status_code != 429 or attempt == MAX_RETRIES:
                break
            # Rate limited: honor Retry-After if sent, else back off exponentially.
            try:
                delay = float(resp.headers.get("Retry-After", ""))
            except ValueError:
                delay = BACKOFF_BASE_SECONDS * (2 ** attempt)
            logger.warning("Scryfall 429, retrying in %.1fs: %s", delay, url)
            time.sleep(delay)

        if resp.status_code == 404:
            return None
        try:
            resp.raise_for_status()
        except requests.HTTPError as e:
            logger.warning("Scryfall request returned %s: %s (%s)", resp.status_code, url, e)
            self._miss_log.append((url, f"http error: {e}"))
            self.last_error = f"http {resp.status_code}"
            return None
        return resp.json()

    def get_by_set_number(self, set_code, collector_number):
        """Exact printing lookup — the preferred path for owned collection cards."""
        url = f"{SCRYFALL_API}/cards/{set_code.strip().lower()}/{str(collector_number).strip()}"
        data = self._get(url)
        if data is None:
            self._miss_log.append((f"{set_code}/{collector_number}", "not found by set+number"))
        return data

    def get_by_id(self, scryfall_id):
        """Direct lookup by Scryfall's permanent per-printing ID — the
        fastest, most precise way to re-fetch a card you already have.
        Used by dashboard_lib/refresh.py to pick up changed prices,
        legality, or Game Changer / Reserved List membership over time,
        without needing to re-resolve by name or set+number."""
        url = f"{SCRYFALL_API}/cards/{scryfall_id}"
        data = self._get(url)
        if data is None:
            self._miss_log.append((scryfall_id, "not found by id"))
        return data

    def get_by_name(self, name):
        """
        Name-based lookup for cards without a pinned printing (e.g. new
        maybeboard adds). Tries exact match, then MDFC front face, then fuzzy.
        Returns whatever printing Scryfall considers canonical/default —
        NOT necessarily the printing you own, so treat this as a placeholder
        until reconciled against your actual collection.
        """
        name = name.strip()
        front_face = name.split(" // ")[0].strip()

        data = self._get(f"{SCRYFALL_API}/cards/named", params={"exact": name})
        if data:
            return data
        if self.last_error:  # throttled/offline: fallbacks would just pile on
            return None

        if front_face != name:
            data = self._get(f"{SCRYFALL_API}/cards/named", params={"exact": front_face})
            if data:
                return data
            if self.last_error:
                return None

        data = self._get(f"{SCRYFALL_API}/cards/named", params={"fuzzy": front_face})
        if data:
            return data

        self._miss_log.append((name, "not found by exact or fuzzy name"))
        return None

    def get_all_printings(self, name):
        """ALL printings of a card by exact name, via Scryfall's search
        endpoint (`unique=prints`) — used by the dashboard's Collection
        tab "look up more printings" button (Prompt Pass 6) so a card
        already known under one printing can offer every other printing
        too, not just the one(s) already fetched. Unlike get_by_name()
        (which returns Scryfall's single "default" printing as a
        placeholder), this deliberately fetches the full print run for a
        card the user has explicitly asked to see more printings of.
        Tries the full name first, then the MDFC front face if that
        misses. Returns a list of card JSON objects (possibly empty; NOT
        None on a miss, so callers can treat "nothing found" uniformly
        without a None-check)."""
        name = name.strip()
        front_face = name.split(" // ")[0].strip()

        data = self._get(
            f"{SCRYFALL_API}/cards/search",
            params={"q": f'!"{name}"', "unique": "prints", "order": "released", "dir": "desc"},
        )
        if data and data.get("data"):
            return data["data"]

        if front_face != name:
            data = self._get(
                f"{SCRYFALL_API}/cards/search",
                params={"q": f'!"{front_face}"', "unique": "prints", "order": "released", "dir": "desc"},
            )
            if data and data.get("data"):
                return data["data"]

        self._miss_log.append((name, "no printings found by exact-name search"))
        return []

    def print_misses(self):
        if not self._miss_log:
            print("  (no Scryfall lookup misses)")
            return
        print(f"  {len(self._miss_log)} unresolved Scryfall lookups:")
        for query, reason in self._miss_log:
            print(f"    - {query}: {reason}")


def to_card_row(data):
    """Normalize a Scryfall card JSON object into a `cards` table row dict."""
    if not data:
        return None

    image_uri = None
    if data.get("image_uris"):
        image_uri = data["image_uris"].get("normal") or data["image_uris"].get("large")
    elif data.get("card_faces"):
        face0 = data["card_faces"][0]
        if face0.get("image_uris"):
            image_uri = face0["image_uris"].get("normal") or face0["image_uris"].get("large")

    oracle_text = data.get("oracle_text")
    if not oracle_text and data.get("card_faces"):
        oracle_text = " // ".join(
            f.get("oracle_text", "") for f in data["card_faces"] if f.get("oracle_text")
        )

    legalities = data.get("legalities", {})
    prices = data.get("prices", {}) or {}
    price = prices.get("usd") or prices.get("usd_foil") or prices.get("usd_etched")
    # Foil price kept separately so a foil copy can be valued on its own finish.
    price_foil = prices.get("usd_foil") or prices.get("usd_etched")

    type_line = data.get("type_line", "") or ""

    # Collection Variants (Phase 2): "showcase" lives in Scryfall's
    # frame_effects array; "borderless" is a border_color value rather
    # than a frame_effect. MDFCs can carry per-face frame_effects, so fall
    # back to the front face's list if the top-level one is empty/absent.
    frame_effects = data.get("frame_effects") or []
    if not frame_effects and data.get("card_faces"):
        frame_effects = data["card_faces"][0].get("frame_effects") or []
    is_showcase = "showcase" in frame_effects
    is_borderless = (data.get("border_color") == "borderless")

    return {
        "scryfall_id": data["id"],
        "oracle_id": data.get("oracle_id"),
        "name": data["name"],
        "set_code": data["set"],
        "collector_number": data["collector_number"],
        "type_line": type_line,
        "mana_cost": data.get("mana_cost"),
        "cmc": data.get("cmc"),
        "color_identity": ",".join(data.get("color_identity", [])),
        "oracle_text": oracle_text,
        "rarity": data.get("rarity"),
        "image_uri": image_uri,
        "is_basic_land": 1 if type_line.startswith("Basic Land") else 0,
        # Pulled live from Scryfall's own official field — reflects WotC's
        # Commander Bracket Game Changers list and updates automatically
        # as Scryfall's data changes, no manual seed list to maintain.
        "is_game_changer": 1 if data.get("game_changer") else 0,
        # Its subcategory (combo / fastmana / disruption / advantage / tutor),
        # also Scryfall's own field; absent on cards that aren't Game Changers.
        "game_changer_category": (data.get("game_changer_category") or None) if data.get("game_changer") else None,
        # Also pulled live from Scryfall's `reserved` field — no manual
        # list to maintain here either.
        "is_reserved": 1 if data.get("reserved") else 0,
        # Collection Variants (Phase 2) — see note above to_card_row().
        "is_showcase": 1 if is_showcase else 0,
        "is_borderless": 1 if is_borderless else 0,
        "commander_legal": 1 if legalities.get("commander") == "legal" else 0,
        "current_price_usd": float(price) if price else None,
        "current_price_usd_foil": float(price_foil) if price_foil else None,
        "price_updated_at": None,  # set by caller to today's date
        "last_fetched_at": None,   # set by caller to today's date
    }


if __name__ == "__main__":
    # quick manual smoke test: python scryfall_lookup.py "Sol Ring"
    if len(sys.argv) > 1:
        client = ScryfallClient()
        result = client.get_by_name(" ".join(sys.argv[1:]))
        print(to_card_row(result))
        client.print_misses()
    else:
        print("Usage: python scryfall_lookup.py <card name>")
