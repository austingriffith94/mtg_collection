# tests/

pytest suite that runs against a throwaway in-memory SQLite database built
from `schema.sql` (see `conftest.py`) — it never touches `mtg_collection.db`.

Run from the project root, in an environment with the dashboard's packages
plus pytest (`pip install -r requirements-dev.txt`):

    python -m pytest tests

- `conftest.py` — `conn` (fresh empty DB) and `add_card` (insert a minimal
  card row) fixtures.
- `test_tag_panel.py` — the tag review panel: Apply and Undo, which rows start
  ticked, definition drafts, and the pop-up through the real Deck Editor page.
- `test_collection_writes.py` — add / bulk-update / delete / prune of
  collection lots (the code behind the Collection page's Edit mode).
- `test_deck_changes.py` — the `deck_changes` table's creation on an older
  database and the backfill from the superseded `maybeboard` /
  `deck_swap_queue` tables (Workbench rework, Phase 0).
- `test_deck_changes_writes.py` — the idea -> planned -> applied/dropped
  lifecycle (Phase 1), the stale-idea auto-drop and conflict resolution
  (Phase 2), and the places that used to read the maybeboard.
- `test_plan_availability.py` — the plan allocator (Phase 2): allocating
  your actual copies across a whole queue of shortlist rows instead of
  answering each row in isolation, matching on `oracle_id`, and treating a
  NULL `collection.quantity` as one copy rather than none.
- `test_contention.py` — contention table, buy list and Card Lookup (Phase 3).
- `test_tag_order.py` — primary and secondary tags: `card_tags.position`
  surviving every read, compare and rewrite of a card's tags.
- `test_tag_vocab.py` — tag vocabularies computed on read, definitions, and
  the one-time copy into the `function` layer.
- `test_reconcile.py` — reconciliation (Phase 4): unlocated lots, the
  per-deck list-vs-physical diff in both directions, build status, and
  `move_lot()` splitting a lot when only some copies move.
- `test_deck_history.py` — change history, the deck comparison matrix and
  tile status strips (Phase 5): timeline ordering, the games-between-changes
  day rule, dropped rows not starting a period, and per-deck counts.
- `test_advisor.py` — advisor grounding layer (see
  `dashboard_lib/advisor/README.md`): role heuristics, candidate pool, guard
  validation and the retry loop, offline via `FakeProvider`. The `test_eval_*`
  cases are the starter eval set (fabricated name, misquote, wrong role...).
- `test_deck_lifecycle.py` — brewing and dismantling (Phase 6): the
  sourcing plan's buckets being mutually exclusive and summing to the
  non-basic count, donor-deck impact (including the leftover lot that costs
  its deck nothing), the dismantle split into direct transfer / box /
  strays, each row carrying its own deck's printing, staging writing
  nothing physical, a transfer's lot moving source -> target without a stop
  at "Box", and the pure-add / pure-remove apply paths.

- `test_edit_buys.py` and `test_collection_writes.py` also cover docs/archive/UNOWNED_LOTS_PLAN.md: no lot for an
  unowned card, the buy list's needed / ideas split, Bought with another printing, a new lot's required fields,
  blank-lot delete (backup first, re-check, no log), and the Clean up checks.
- `test_pages_smoke.py` — `AppTest` smoke run of every page against a small
  temp database on disk (never the real one): each page through the
  `dashboard.py` router, and each page except Home on its own. Also checks
  the shared current deck (UI plan Phase 2): every deck page opens on it,
  it carries across pages, a `?deck_id=` param seeds it once, and creating a
  deck in the Deck Editor selects the new one.
- `test_finish_edit.py` — docs/archive/EDIT_FLOW_PLAN.md Phase 0: `card_view.result_from_lines()`, and through
  `AppTest` that a write's message shows exactly once after `finish_edit()`'s rerun (toasts for one or
  two lines, one success list for more, warnings and errors alongside). Page adoption is covered by
  `test_pages_smoke.py` (rename, Shortlist add, game delete, Workbench contention drop, Location catalog).
- `test_edit_flow.py` — docs/archive/EDIT_FLOW_PLAN.md Phase 1: one scenario run through every entry point that can
  express it (add bar write, each Board op, `apply_change()`'s three shapes),
  each on a fresh database, asserting they leave the same list and collection. Then the rules one at a
  time: a Box copy before the buy list, never another deck's copy, splitting a lot, −1 on an
  under-sleeved deck, printing swaps, basic lands, Undo putting each copy back (and deleting a purchase's
  lot), brewing / dismantled decks, and lot-only `move_copies()`. The page side (add bar toast, Mainboard
  save dialog, the Build it dialog (mark-built count, a build moving a copy), Reconcile "Sleeved here", Board Undo) is in `test_pages_smoke.py`.
- `test_edit_basics.py` — docs/archive/EDIT_FLOW_PLAN.md Phase 7: a basic land through every entry point in three collection
  states (no lot, tracked in Box, tracked in another deck) — list changes, collection untouched, one `bulk` move,
  a history row and one `bulk=1` move-log row with its `change_id`; Undo, ignored sources, and that the buy list,
  contention, Reconcile, Build it and deck-sync never list one.
- `test_edit_build.py` — docs/archive/EDIT_FLOW_PLAN.md Phase 5: `writes.build_deck()` (dry run == real run, storage / Auto /
  donor sources, donor first, selections, flag clearing, "to pull" reporting) and the Advisor's
  `add_advisor_idea()`.
- `test_edit_sources.py` — docs/archive/EDIT_FLOW_PLAN.md Phase 2: picking the storage Location an add comes from
  and where a removal goes — the reads, refusal before writing, history rows, staged rows, the
  allocator's pinned rows and brewing claims, and the Board's source / dest actions.
- `test_edit_takes.py` — docs/archive/EDIT_FLOW_PLAN.md Phase 3: taking a card from another deck. A direct take
  (both lists, the lot moving deck to deck, linked history rows, every refusal writing nothing), a
  brewing receiver's lopsided pair, staged takes (the pair, guards, apply / drop / demote / re-point /
  reopen from either side), dismantle pairs, the allocator and conflicts, delete / rename of a deck in a
  pair, the Workbench's one-row-per-pair view, the Board payload and actions, Card Lookup. The page
  side (add bar confirm and cancel, a Shortlist tab holding a take and planning one with nothing cut, the
  Workbench applying a pair, Card Lookup's Pending moves) is in `test_pages_smoke.py`; the Board's menus were clicked in headless Edge.
- `test_collection_moves.py` — docs/archive/EDIT_FLOW_PLAN.md Phase 6: each lot writer logs exactly the moves it made
  (new copy record, move, split, quantity up/down, delete, bulk, prune, a deck's deletion), a rename logs
  none, Phase 1's deck edits log with their `change_id`, and `queries.deck_sync_offers()` /
  `writes.sync_deck_lists()` offer and apply list changes without moving a lot twice. The page side (a
  Collection save asks about the list, the dialog's two answers, Card Lookup's "Where copies went") is in
  `test_pages_smoke.py`. A click inside a real `st.dialog` reruns only the dialog, which `AppTest` can't
  do, so the answer buttons are driven through a script that opens the dialog on every run; the
  fragment-scoped rerun for a multi-deck dialog was checked in headless Edge against a scratch database.
- `test_current_deck.py` — pure tests of `card_view.seed_current_deck()` and
  `resolve_current_deck()` with a dict standing in for session state.
- `test_nav.py` — the page registry in `dashboard_lib/nav.py` matches the
  files in `pages/`, and the Decks page keeps its `Decks` URL.
- `test_goldfish.py` — docs/archive/GOLDFISH_PLAN.md Phase 1: `goldfish_payload()` (commander and partner out of the library, `qty` per card, no-commander and short-library warnings), `parse_cost()`, `mana_abilities()`, `enters_tapped()` and per-face `card_faces()` for MDFCs, split cards and costless faces. The game rules are JS (`components/goldfish.js`) and are not covered here: they were checked in headless Edge, and the Goldfish page's smoke test only loads it.
- `test_game_changer_category.py` — `cards.game_changer_category` (Scryfall's Game Changer subcategory): the parser, new-card insert, Card Data refresh (stores the category, reports cards dropped from the list), the additive column upgrade, the `deck_game_changers` view replacement and `deck_game_changers()` labels. Offline, fake Scryfall client.
- `test_brackets.py` — `dashboard_lib/brackets.py` (the per-bracket rules, labels, `rules_summary`) and how the advisor's context and guard apply them: combos barred in brackets 1–3, Game Changer limits (3 in bracket 3, 6 in bracket 4), the fast-mana limit, the fast-mana computed fact.
- `test_bracket_floor.py` — the bracket floor (`brackets.bracket_floor`, `bracket_issues`, `floor_text`, `over_limit_text`, `change_notes`), `queries.deck_bracket_counts` (two-card combos only, combos unchecked when never synced) and the shared `bracket_notice` widget under AppTest (warning when over the limit, toast on a new Game Changer).
- `test_binder.py` — docs/archive/BINDER_PLAN.md Phases 2 and 4 (the Collection Editor add notice, `reasons_for_new_lot`): `binder.binder_candidates()` and friends on a small fixture: deck, Binder, basic and blank lots never listed; skip_locations (case-blind) and unlocated lots; the value rule with the finish-aware copy value; Reserved List / Game changer switches; dismissals in every printing and Undo; `planned_for` from a brewing deck's saved choice or a pinned `source='storage'` row (not Auto); partial moves; settings validation and round trip; the refresh summary's `binder_new`; the additive table upgrade.
- `test_deck_board.py` — docs/archive/VISUAL_DECK_PLAN.md Phase A: `board_payload()`
  (commander first, MDFC land flags, not-owned flags, URL-only images,
  payload size), plus Phase B's `apply_board_action()`: each op's effect on
  `deck_cards`, `deck_changes` history rows and tags, each returned undo
  restoring the prior state, and malformed / stale actions raising; and
  Phase C's Shortlist payload (verdicts across decks, name-only planned
  swaps, "cut for" marks) and plan / unpair / apply, with `apply` compared
  table-for-table against `writes.apply_changes()` (the Shortlist tab's
  path), plus drop / add / reopen (including typed-name ideas linked through
  the resolver). The JS itself is checked by hand; smoke tests in `test_pages_smoke.py` cover the Decks page (View = Stacks), the Deck Editor Board tab (add bar, Shortlist ideas / planned swap) and the edit/undo glue (incl. plan then apply).
- `test_static_images.py` — UI plan Phase 4: cached images become
  `app/static/` URLs on screen and data: URIs only when embedded (the deck
  sheet), the one-time `image_cache/` → `static/image_cache/` move
  (nested files, idempotent, never overwrites), and AppTest checks that the
  Collection grid carries no base64 and that the Downloads page builds the
  deck sheet (with embedded art) only when Build is pressed. Uses a temp `static/`, never the real one.

The `add_card` fixture gives every card an `oracle_id` derived from its
name, so printings sharing a name group together the way real Scryfall data
does. Pass `oracle_id=` explicitly where name and oracle identity need to
come apart, or `oracle_id=False` for a card with none at all.

- `test_formatting.py` — pure `formatting.py` helpers: image-path / URL guards
  against pandas NaN (the home-page crash), mana-curve buckets, mana-symbol URLs,
  deck accent colors, and the win-rate color scale.
- `test_card_view_render.py` — `card_view` rendering helpers with `st.markdown`
  captured: the deck image fallback chain, the landing grid on all-NaN image
  columns, the Decks page header and accent CSS, the win-rate Styler.
- `test_probability.py` — color-source counting, per-card and commander cast
  curves (including the one-land-drop-per-turn floor), expected-count helpers.
- `test_deck_queries.py` — `list_decks_with_covers`, reserved-list and top-10
  price tables, the Collection page's `in_deck` flag, `in_deck_sleeved_count`,
  and the retired EDHREC salt column.
- `test_card_lookup.py` — name search, printing lookup, `auto_add_to_collection`,
  and `fetch_additional_printings` with the Scryfall client mocked.
- `test_moxfield_collection_export.py` — the Moxfield collection CSV export
  (the list-paste import is `test_moxfield_import.py`).
- `test_game_tracking.py` — the Add Game form logic, `create_game` /
  `update_game` rules, deleting a deck that has logged games, ELO and
  head-to-head.
- `test_locations.py` — `location_catalog` (fresh and upgrade), its writes,
  `location_options()`, `card_inventory_status()`.
- `test_deck_swap.py` — `delete_deck`'s Location handling and the basic
  `execute_swap` cases (deeper coverage is in `test_deck_changes_writes.py`).
- `test_spellbook.py` — the Commander Spellbook combo cache: payload building,
  response normalizing, the combo text, save / clear / read, owned-card
  quantities, and the bulk path off a DataFrame (the NaN regression). The
  network client is faked.

New tests go here as `test_*.py` with real asserts. There is no separate
folder of standalone scripts: when a change retires something a test checks,
update or delete that test in the same change.
