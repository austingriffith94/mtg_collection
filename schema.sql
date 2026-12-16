-- ============================================================
-- MTG Collection & Deck Dashboard — SQLite Schema
-- ============================================================
PRAGMA foreign_keys = ON;

-- ------------------------------------------------------------
-- Card reference table (lazily populated from Scryfall).
-- One row per SPECIFIC PRINTING (scryfall id), not per oracle card,
-- since we need exact set/collector number for Moxfield export
-- and for showing the correct card art.
-- ------------------------------------------------------------
CREATE TABLE cards (
    scryfall_id       TEXT PRIMARY KEY,
    oracle_id         TEXT,               -- groups same card across printings
    name              TEXT NOT NULL,      -- includes " // " for MDFCs
    set_code          TEXT NOT NULL,
    collector_number  TEXT NOT NULL,
    type_line         TEXT,
    mana_cost         TEXT,
    cmc               REAL,
    color_identity    TEXT,               -- comma-sep, e.g. "B,R"
    oracle_text       TEXT,
    rarity            TEXT,
    image_uri         TEXT,               -- remote Scryfall URL (fallback)
    local_image_path  TEXT,               -- relative path under image_cache/, once downloaded
    is_basic_land     BOOLEAN DEFAULT 0,
    is_game_changer   BOOLEAN DEFAULT 0,
    game_changer_category TEXT,           -- Scryfall's `game_changer_category` (combo, fastmana,
                                          -- disruption, advantage, tutor); NULL if not a Game Changer
    is_reserved      BOOLEAN DEFAULT 0,  -- Scryfall's `reserved` field (Reserved List)
    is_showcase       BOOLEAN DEFAULT 0,  -- Scryfall frame_effects contains "showcase"
    is_borderless     BOOLEAN DEFAULT 0,  -- Scryfall border_color == "borderless"
    commander_legal   BOOLEAN DEFAULT 1,
    current_price_usd REAL,
    current_price_usd_foil REAL,          -- Scryfall usd_foil, else usd_etched; NULL until refreshed
    price_updated_at  DATE,
    last_fetched_at   DATE,
    edhrec_salt       REAL              -- EDHREC salt score. Feature retired in Prompt
                                         -- Pass 5 (no clean, low-overhead data source was
                                         -- found — see PROJECT_STATE.md); the column is
                                         -- kept non-destructively per schema policy so any
                                         -- values entered before that pass aren't lost, but
                                         -- the app no longer reads or writes it
);
CREATE INDEX idx_cards_name ON cards(name);
CREATE INDEX idx_cards_oracle ON cards(oracle_id);

-- ------------------------------------------------------------
-- Physical collection. One row per printing, finish and Location
-- (docs/archive/LOT_CONSOLIDATION_PLAN.md): "my copies of this printing, in this
-- finish, at this place", not one purchase. The writers in
-- dashboard_lib/writes.py fold copies arriving at an occupied place into
-- the row already there, and idx_collection_place below enforces it.
-- date_acquired, source and price_paid are best-effort labels: on a merge
-- the prices add and the oldest purchase's date and source are kept.
-- ------------------------------------------------------------
CREATE TABLE collection (
    collection_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    scryfall_id        TEXT NOT NULL REFERENCES cards(scryfall_id),
    quantity           INTEGER,           -- NULL or 0 = no count (a basic land's, or an uncounted lot): one copy when
                                          -- `location` is set. No quantity AND no location is not a copy, so no row is
                                          -- kept for it (docs/archive/UNOWNED_LOTS_PLAN.md)
    foil               BOOLEAN NOT NULL DEFAULT 0,
    location           TEXT,              -- free text: box code OR deck name if sleeved in
    date_acquired      DATE,
    price_paid         REAL,
    source             TEXT               -- acquisition batch, e.g. "Mana Pool", "CK"
);
CREATE INDEX idx_collection_card ON collection(scryfall_id);
CREATE INDEX idx_collection_location ON collection(location);
-- One row per place. An expression index, so a blank and a NULL Location
-- are the same place (plain NULLs are distinct in a unique index). Keep in
-- step with queries.PLACE_INDEX_SQL, which adds it to older databases.
CREATE UNIQUE INDEX idx_collection_place
    ON collection(scryfall_id, foil, TRIM(COALESCE(location, '')));

-- ------------------------------------------------------------
-- Move log (EDIT_FLOW_PLAN.md Phase 6): one row per physical step a copy
-- took, whichever page made it — written by the lot writers in
-- dashboard_lib/writes.py, never by hand. Answers "where did my Blood
-- Crypt go?" (Card Lookup's History).
--
-- No foreign keys on purpose: a deleted lot's history has to survive it,
-- so collection_id, scryfall_id and card_name are copies taken at write
-- time. from_location / to_location are text, and are HISTORY — a deck
-- rename leaves them as they were, like an applied deck_changes row.
--   NULL  = no copy on that side: from NULL is "new copy record" (a lot
--           added or imported), to NULL is "deleted" (a lot removed,
--           pruned, or shrunk)
--   ''    = the copy exists but had no Location recorded
-- reason: deck_edit, apply, reconcile, dismantle, collection_edit,
--         import, prune, deck_delete, purchase, build, binder, binder_out.
-- ------------------------------------------------------------
CREATE TABLE collection_moves (
    move_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    collection_id   INTEGER,
    scryfall_id     TEXT,
    card_name       TEXT,
    quantity        INTEGER,           -- NULL = an untracked lot moved whole
    from_location   TEXT,
    to_location     TEXT,
    reason          TEXT NOT NULL,
    change_id       INTEGER,           -- the deck_changes row behind it, when there is one
    moved_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    bulk            INTEGER DEFAULT 0  -- 1 = a basic land joining/leaving a deck's list
                                       -- (EDIT_FLOW_PLAN.md Phase 7): no lot, and the
                                       -- NULL side is the basic land supply
);

-- Master list of "standard" (non-deck) storage locations offered in the
-- Editor's Location dropdown (Prompt Pass 13), alongside every currently
-- tracked deck name (queries.location_options() unions the two — a
-- deck's own name is always a valid Location, meaning "sleeved in that
-- deck", without needing its own catalog entry). Seeded with "Box" (also
-- the fallback location a deck's Location rows are reassigned to when
-- that deck is deleted or a Swap Manager swap removes a card from it —
-- see writes.DEFAULT_LOCATION) and "Lands Box". Adding/removing entries
-- here only changes what the dropdown offers; it never touches any
-- collection row's existing Location value — same pattern as
-- theme_catalog/game_changer_category_catalog/mana_tag_catalog above.
CREATE TABLE location_catalog (
    location  TEXT PRIMARY KEY
);

-- General key/value settings store (docs/BINDER_PLAN.md Phase 2). Values are
-- text; each reader parses its own keys and falls back to its default when a
-- key is missing or unreadable (dashboard_lib/binder.py: the binder.* keys).
CREATE TABLE app_settings (
    key    TEXT PRIMARY KEY,
    value  TEXT
);

-- Cards the user marked "Not for binder" (docs/BINDER_PLAN.md). Keyed by
-- card, not printing: oracle_id, or "name:<casefolded name>" for a card row
-- with no oracle_id (binder.card_key). Never expires. `name` is only there so
-- the Show-dismissed list reads without a join.
CREATE TABLE binder_dismissed (
    oracle_id     TEXT PRIMARY KEY,
    name          TEXT,
    dismissed_at  DATE
);

-- ------------------------------------------------------------
-- Decks
-- ------------------------------------------------------------
CREATE TABLE decks (
    deck_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT NOT NULL UNIQUE,
    commander         TEXT,
    partner           TEXT,
    representative    TEXT,               -- display name (commander + partner combined)
    color_identity    TEXT,
    deck_type         TEXT DEFAULT 'Commander',
    initially_built   DATE,
    description       TEXT,
    combos            TEXT,
    tutors            TEXT,
    bracket           INTEGER,
    interaction       INTEGER,            -- 0-5 scale (same as bracket)
    cover_image_path  TEXT,             -- relative path under image_cache/deck_covers/,
                                         -- a user-picked PNG shown as the deck's thumbnail
                                         -- (Editor -> Deck Info); NULL if none set
    build_state       TEXT              -- NULL | 'brewing' | 'dismantled' (Phase 6).
                                         -- NULL means a normal built deck. 'brewing' = the
                                         -- list exists but the cards are still elsewhere;
                                         -- 'dismantled' = taken apart, list + history kept.
                                         -- Build *completion* is derived, not stored (see
                                         -- queries.BUILD_STATES); only intent lives here.
    -- Note: there is no "retired"/active distinction — every tracked deck
    -- is assumed active. (Phase 1 removed the earlier is_active/
    -- successor_deck_id columns; see delete_deck() in writes.py for how a
    -- deck that's genuinely gone is removed instead.) build_state above is
    -- NOT a revival of that: it is a transient build-workflow flag you
    -- clear by marking the deck built, not a permanent active/retired axis.
);

-- Ranked (1-3) win conditions / strengths / weaknesses, each "Label: Description"
CREATE TABLE deck_win_conditions (
    deck_id     INTEGER NOT NULL REFERENCES decks(deck_id),
    rank        INTEGER NOT NULL CHECK(rank IN (1,2,3)),
    label       TEXT,
    description TEXT,
    PRIMARY KEY (deck_id, rank)
);

CREATE TABLE deck_strengths (
    deck_id     INTEGER NOT NULL REFERENCES decks(deck_id),
    rank        INTEGER NOT NULL CHECK(rank IN (1,2,3)),
    label       TEXT,
    description TEXT,
    PRIMARY KEY (deck_id, rank)
);

CREATE TABLE deck_weaknesses (
    deck_id     INTEGER NOT NULL REFERENCES decks(deck_id),
    rank        INTEGER NOT NULL CHECK(rank IN (1,2,3)),
    label       TEXT,
    description TEXT,
    PRIMARY KEY (deck_id, rank)
);

-- Theme matrix: main (M) / sub (S) role per theme per deck
CREATE TABLE deck_themes (
    deck_id  INTEGER NOT NULL REFERENCES decks(deck_id),
    theme    TEXT NOT NULL,
    role     TEXT NOT NULL CHECK(role IN ('main','sub')),
    PRIMARY KEY (deck_id, theme, role)
);

-- Master list of theme names offered in the Editor's Themes dropdown
-- (Phase 2). Seeded once from whatever distinct theme names already
-- exist in deck_themes (see queries.ensure_schema()'s bootstrap for
-- upgraded pre-Phase-2 databases). Adding/removing entries
-- here only affects what the dropdown offers; it never touches existing
-- deck_themes assignments.
CREATE TABLE theme_catalog (
    theme  TEXT PRIMARY KEY
);

-- ------------------------------------------------------------
-- Decklist (mainboard). Quantity supports basics (e.g. 10 Mountain).
-- ------------------------------------------------------------
CREATE TABLE deck_cards (
    deck_id      INTEGER NOT NULL REFERENCES decks(deck_id),
    scryfall_id  TEXT NOT NULL REFERENCES cards(scryfall_id),
    quantity     INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (deck_id, scryfall_id)
);

-- ------------------------------------------------------------
-- Maybeboard (its own table — distinct workflow from mainboard:
-- review flag, a suggested main-deck card to replace, and notes)
-- ------------------------------------------------------------
CREATE TABLE maybeboard (
    deck_id          INTEGER NOT NULL REFERENCES decks(deck_id),
    scryfall_id      TEXT NOT NULL REFERENCES cards(scryfall_id),
    review_flag      BOOLEAN DEFAULT 0,
    replace_scryfall_id TEXT REFERENCES cards(scryfall_id),  -- resolved match, nullable
    replace_card_name   TEXT,   -- raw text fallback if resolution failed
    notes            TEXT,
    PRIMARY KEY (deck_id, scryfall_id)
);

-- ------------------------------------------------------------
-- Editor's Swap Manager tab: planned-but-not-yet-applied "Add Card A ->
-- Replace Card B" swaps. Persisted (not session-only) so the queue
-- survives closing the dashboard between sessions — it's a scratchpad
-- of changes you're still weighing, not a change that's been applied.
-- Only Execution Confirmation's "Confirm & apply" (writes.execute_swap)
-- ever touches deck_cards/collection; rows here are pure bookkeeping.
-- ------------------------------------------------------------
CREATE TABLE deck_swap_queue (
    queue_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    deck_id            INTEGER NOT NULL REFERENCES decks(deck_id),
    add_name           TEXT NOT NULL,
    remove_scryfall_id TEXT NOT NULL REFERENCES cards(scryfall_id),
    remove_name        TEXT NOT NULL,
    quantity           INTEGER NOT NULL DEFAULT 1,
    queued_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ------------------------------------------------------------
-- Deck change lifecycle (Workbench rework, Phase 0 — see
-- IMPLEMENTATION_PLAN.md).
--
-- ONE table for what used to be three separate concerns, because they are
-- the same row at three points in its life:
--
--   status='idea'     a card I'm considering for this deck   (was: maybeboard)
--   status='planned'  paired with a cut and staged to apply  (was: deck_swap_queue)
--   status='applied'  executed; immutable history            (was: nothing — lost)
--   status='dropped'  considered and rejected, kept on purpose
--
-- The old `maybeboard` and `deck_swap_queue` tables above are deliberately
-- left in place and untouched as a frozen pre-rework backup, per this
-- project's additive/non-destructive schema policy — but nothing reads or
-- writes them any more.
--
-- 'dropped' exists so a rejected idea isn't deleted: without it, the same
-- card gets re-evaluated from scratch next month with no memory of why it
-- lost last time.
--
-- An 'idea' may have no remove target (an unpaired thought) and may name a
-- card you don't own (a brew/wishlist entry resolved against Scryfall) —
-- hence both halves being nullable, with the CHECK below ensuring a row
-- still does *something*. add_name/remove_name are free-text fallbacks for
-- when printing resolution failed, mirroring the convention the old
-- deck_swap_queue.add_name and maybeboard.replace_card_name used.
-- ------------------------------------------------------------
CREATE TABLE deck_changes (
    change_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    deck_id             INTEGER NOT NULL REFERENCES decks(deck_id),
    status              TEXT NOT NULL DEFAULT 'idea'
                        CHECK(status IN ('idea','planned','applied','dropped')),
    add_scryfall_id     TEXT REFERENCES cards(scryfall_id),  -- NULL for a pure removal
    add_name            TEXT,
    remove_scryfall_id  TEXT REFERENCES cards(scryfall_id),  -- NULL while unpaired
    remove_name         TEXT,
    quantity            INTEGER NOT NULL DEFAULT 1,
    review_flag         BOOLEAN DEFAULT 0,
    notes               TEXT,
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    planned_at          TIMESTAMP,   -- set on idea -> planned
    resolved_at         TIMESTAMP,   -- set on -> applied / dropped
    dest_location       TEXT,        -- Phase 6: where a removal's physical copy goes.
                                     -- NULL = back to storage ("Box"), the original and
                                     -- still-default behaviour. A dismantle feeding
                                     -- another deck sets it to that deck's name, so the
                                     -- lot moves source -> target with no stop in the box.
    -- EDIT_FLOW_PLAN.md Phase 2: where an ADD's copy comes from. NULL = Auto (a copy
    -- already sleeved here, then free copies in storage biggest lot first, then a
    -- starter lot). 'storage' = take it from `source_location`, a storage Location.
    -- 'deck' (Phase 3) = another deck, source_location = its name. 'buy' (Phase 4) = a
    -- planned purchase: the card is on the list, no lot exists, source_location is NULL.
    -- Also written on the 'applied' rows direct edits log, so History can say
    -- "added from Lands Box"; dest_location is likewise set there when a removal
    -- named where its copy went.
    source              TEXT,
    source_location     TEXT,
    -- EDIT_FLOW_PLAN.md Phase 3: a card taken from another deck is a linked PAIR —
    -- a removal on the donor deck (dest_location = the receiving deck) and an add
    -- on the receiving deck (source = 'deck', source_location = the donor). Each
    -- row's linked_change_id names the other. Applying either side applies both
    -- (removal first); dropping either drops both. NULL = not part of a pair.
    linked_change_id    INTEGER,
    -- A row must add a card, remove one, or both — never neither.
    CHECK(add_scryfall_id IS NOT NULL OR add_name IS NOT NULL
          OR remove_scryfall_id IS NOT NULL)
);

-- Every query here filters by deck, usually by status too (the Shortlist
-- tab splits on it, the Workbench selects 'planned' across all decks).
CREATE INDEX idx_deck_changes_deck_status ON deck_changes(deck_id, status);

-- ------------------------------------------------------------
-- Commander Spellbook combo cache (see dashboard_lib/spellbook.py).
--
-- Combos detected in a deck by https://commanderspellbook.com's public
-- find-my-combos API, cached here rather than fetched on page load: the
-- dashboard is mostly-offline by design, and combo data only changes when
-- the decklist changes or Spellbook adds a combo. Refreshed on demand from
-- the Decks page (per deck) or Card Database -> Card Data (all decks),
-- exactly like Scryfall card data is.
--
-- This does NOT replace decks.combos — that free-text field stays, for the
-- things an external database can't know (which line you actually pilot
-- toward, house rules, synergies nobody has submitted to Spellbook).
-- Generated data and hand-written notes deliberately live apart.
--
-- `category` is 'included' (every card is in the deck right now) or
-- 'almost' (exactly one card short — Spellbook's own definition, verified
-- empirically; see spellbook.py). The four other response buckets
-- Spellbook returns are not cached: they describe a deck with a different
-- commander or an illegal color identity, so they aren't actionable here.
--
-- uses/requires/missing/produces are NEWLINE-separated lists, not
-- comma-separated: card names routinely contain commas ("Vilis, Broker of
-- Blood") but never newlines, so comma-joining would be ambiguous.
-- `requires` holds generic TEMPLATE requirements (e.g. 'Permanent with
-- "You don''t lose the game..."') which can't be matched to a card name.
--
-- No extra index: the primary key is already led by deck_id, so SQLite's
-- automatic PK index serves every lookup here (all of them filter by deck).
-- ------------------------------------------------------------
CREATE TABLE deck_combos (
    deck_id          INTEGER NOT NULL REFERENCES decks(deck_id),
    combo_id         TEXT NOT NULL,     -- Spellbook variant id, e.g. "1561-2384"
    category         TEXT NOT NULL CHECK(category IN ('included','almost')),
    uses             TEXT,              -- newline-sep card names in the combo
    requires         TEXT,              -- newline-sep template requirements
    missing          TEXT,              -- newline-sep; empty for 'included'
    produces         TEXT,              -- newline-sep results ("Infinite colored mana")
    description      TEXT,              -- Spellbook's step-by-step combo text
    prerequisites    TEXT,              -- notable + easy prerequisites, newline-sep
    mana_needed      TEXT,              -- e.g. "{4}{B}{B}{B}"
    popularity       INTEGER,           -- how many Spellbook decks run it; ranking signal
    bracket_tag      TEXT,              -- Core/Powerful/Spicy/Oddball/Ruthless/Exhibition/Banned
    commander_legal  BOOLEAN DEFAULT 1,
    PRIMARY KEY (deck_id, combo_id, category)
);

-- One row per deck that has ever been synced, so the UI can tell "never
-- fetched" apart from "fetched, and this deck genuinely has no combos" —
-- a distinction deck_combos alone can't express (both are zero rows).
CREATE TABLE deck_combo_sync (
    deck_id        INTEGER PRIMARY KEY REFERENCES decks(deck_id),
    fetched_at     TIMESTAMP,
    identity       TEXT,                -- color identity Spellbook resolved, e.g. "BRG"
    included_count INTEGER,
    almost_count   INTEGER
);

-- ------------------------------------------------------------
-- Flexible multi-valued tagging (strategy tags, Rule 0 tags, etc.)
-- Supports many tags per card-in-deck. There is deliberately no
-- deck-level tags table — deck-level notes live in decks.description/
-- combos/tutors instead (see the Editor page's "Card Tags" tab, moved
-- here from the earlier standalone Tag Editor page).
-- ------------------------------------------------------------
CREATE TABLE tags (
    tag_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    tag_type  TEXT NOT NULL,     -- 'strategy', 'rule0', or any custom category
    label     TEXT NOT NULL,
    UNIQUE(tag_type, label)
);

-- Card tags are scoped to a specific deck (same card can carry
-- different strategy tags in different decks)
CREATE TABLE card_tags (
    deck_id      INTEGER NOT NULL REFERENCES decks(deck_id),
    scryfall_id  TEXT NOT NULL REFERENCES cards(scryfall_id),
    tag_id       INTEGER NOT NULL REFERENCES tags(tag_id),
    -- Order within one card, deck and tag_type: the lowest is the primary
    -- tag, the rest are secondary (docs/TAG_SUGGESTIONS_PLAN.md).
    position     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (deck_id, scryfall_id, tag_id)
);

-- A deck's active labels in a tag type, and any definitions saved for them.
-- The full vocabulary is these plus the labels on the deck's cards, computed
-- on read (queries.deck_tag_vocabulary).
CREATE TABLE deck_tag_vocab (
    deck_id     INTEGER NOT NULL REFERENCES decks(deck_id),
    tag_type    TEXT NOT NULL,
    label       TEXT NOT NULL,
    definition  TEXT,
    PRIMARY KEY (deck_id, tag_type, label)
);

-- ------------------------------------------------------------
-- Static reference lists (name-keyed, printing-agnostic — these
-- describe the card itself, not a specific owned printing).
-- Loaded directly from your curated CSVs, no Scryfall calls needed.
-- ------------------------------------------------------------

-- Your custom Game Changer categorization (Combo/Mana/Power/Stax-Unfun/
-- Tutor/Value). Separate from cards.is_game_changer, which is pulled
-- live from Scryfall's own official `game_changer` field — this table
-- adds the sub-category Scryfall's flat boolean doesn't provide, and
-- lets us detect drift between your list and Scryfall's (see
-- deck_game_changers view below).
CREATE TABLE game_changer_tags (
    card_name  TEXT NOT NULL,
    tag        TEXT NOT NULL,   -- Combo, Mana, Power, Stax/Unfun, Tutor, Value
    PRIMARY KEY (card_name, tag)
);

-- Master list of Game Changer categories offered in the Editor's Game
-- Changers dropdown (Phase 2). Seeded once from whatever distinct tag
-- values already exist in game_changer_tags. Adding/removing entries here only
-- affects what the dropdown offers; it never touches existing
-- game_changer_tags assignments.
CREATE TABLE game_changer_category_catalog (
    category  TEXT PRIMARY KEY
);

-- Optimized-mana categorization (Fast, Dual, Shockland, Fetch, Ritual,
-- Mana Doubler, Medallion, Moxen, etc.) — reconstructs the "Optimized
-- Mana" footnote from your old PDFs, computed dynamically per deck.
CREATE TABLE mana_tags (
    card_name  TEXT NOT NULL,
    tag        TEXT NOT NULL,
    PRIMARY KEY (card_name, tag)
);

-- Master list of Optimized-mana categories offered in the Editor's Mana
-- Tags dropdown (Prompt Pass 12). Seeded once from whatever distinct tag
-- values already exist in mana_tags. Adding/removing entries here only affects
-- what the dropdown offers; it never touches existing mana_tags
-- assignments — same pattern as game_changer_category_catalog above.
CREATE TABLE mana_tag_catalog (
    tag  TEXT PRIMARY KEY
);

-- ------------------------------------------------------------
-- Game log. Any deck name is allowed (opponents' decks won't
-- always be in `decks`), so deck_id is a nullable, best-effort link.
-- ------------------------------------------------------------
CREATE TABLE games (
    game_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    date     DATE,
    note     TEXT
);

CREATE TABLE game_participants (
    game_id      INTEGER NOT NULL REFERENCES games(game_id),
    deck_name    TEXT NOT NULL,
    deck_id      INTEGER REFERENCES decks(deck_id),   -- NULL if not a tracked deck
    is_own_deck  BOOLEAN NOT NULL DEFAULT 0,
    is_winner    BOOLEAN NOT NULL DEFAULT 0,
    seat         INTEGER,                              -- 1-4, preserves original column order
    player_name  TEXT,                                 -- who piloted this deck this game
                                                         -- (Phase 2, Commander Game Tracking tab;
                                                         -- NULL for games logged before this existed)
    PRIMARY KEY (game_id, seat)
);
CREATE INDEX idx_gp_deck_id ON game_participants(deck_id);
CREATE INDEX idx_gp_deck_name ON game_participants(deck_name);

-- ------------------------------------------------------------
-- Convenience views — win/loss/win-rate computed dynamically,
-- never stored, so they can't go stale.
-- ------------------------------------------------------------
CREATE VIEW deck_stats AS
SELECT
    d.deck_id,
    d.name,
    COUNT(gp.game_id)                                   AS games_played,
    SUM(CASE WHEN gp.is_winner THEN 1 ELSE 0 END)        AS wins,
    SUM(CASE WHEN NOT gp.is_winner THEN 1 ELSE 0 END)    AS losses,
    ROUND(
        1.0 * SUM(CASE WHEN gp.is_winner THEN 1 ELSE 0 END)
        / NULLIF(COUNT(gp.game_id), 0), 3
    )                                                    AS win_rate
FROM decks d
LEFT JOIN game_participants gp ON gp.deck_id = d.deck_id
GROUP BY d.deck_id;

-- Win/loss/win-rate by PLAYER rather than by deck (Phase 2, Commander
-- Game Tracking tab) — only counts participant rows that actually have a
-- player_name recorded, since that field didn't exist before Phase 2 and
-- older game log rows won't have one.
CREATE VIEW player_stats AS
SELECT
    gp.player_name                                      AS player_name,
    COUNT(*)                                             AS games_played,
    SUM(CASE WHEN gp.is_winner THEN 1 ELSE 0 END)        AS wins,
    SUM(CASE WHEN NOT gp.is_winner THEN 1 ELSE 0 END)    AS losses,
    ROUND(
        1.0 * SUM(CASE WHEN gp.is_winner THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0), 3
    )                                                    AS win_rate
FROM game_participants gp
WHERE gp.player_name IS NOT NULL AND TRIM(gp.player_name) != ''
GROUP BY gp.player_name;

CREATE VIEW deck_value AS
SELECT
    dc.deck_id,
    SUM(dc.quantity)                                     AS total_cards,
    SUM(dc.quantity * COALESCE(c.current_price_usd, 0))  AS total_value
FROM deck_cards dc
JOIN cards c ON c.scryfall_id = dc.scryfall_id
GROUP BY dc.deck_id;

-- Reconstructs the old "Optimized Mana" PDF footnote per deck, live —
-- which mana-tag categories are present and which cards carry them.
CREATE VIEW deck_mana_tag_summary AS
SELECT
    dc.deck_id,
    mt.tag,
    GROUP_CONCAT(DISTINCT c.name) AS cards
FROM deck_cards dc
JOIN cards c ON c.scryfall_id = dc.scryfall_id
JOIN mana_tags mt ON mt.card_name = c.name
GROUP BY dc.deck_id, mt.tag;

-- Game Changers actually present in each deck, showing BOTH the live
-- Scryfall flag and your custom category tag side by side. A row with
-- scryfall_flag=1 and custom_tag=NULL means Scryfall has flagged a card
-- your list hasn't caught up to yet (or vice versa) — worth reviewing.
CREATE VIEW deck_game_changers AS
SELECT
    dc.deck_id,
    c.name                AS card_name,
    c.is_game_changer      AS scryfall_flag,
    gct.tag                AS custom_tag
FROM deck_cards dc
JOIN cards c ON c.scryfall_id = dc.scryfall_id
LEFT JOIN game_changer_tags gct ON gct.card_name = c.name
WHERE c.is_game_changer = 1 OR gct.card_name IS NOT NULL
GROUP BY dc.deck_id, c.name;
