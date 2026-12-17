# MTG Collection & Deck Dashboard

> **Note:** `docs/archive/` (finished plans referenced throughout) is gitignored and local-only. On a fresh clone those links won't resolve; earlier copies are in git history, e.g. `git show d1be275:docs/archive/EDIT_FLOW_PLAN.md`.

The foundation layer (the SQLite schema and the card/deck/collection data in it)
is complete and validated. The
Streamlit dashboard is built out across seven pages — Collection, Decks &
Maybeboard, Land & Color Probability, Deck Editor, Collection Editor, Card
Database, Commander Game Tracking, Workbench, and Card Lookup (see
"Running the dashboard" below). Printable sheets are built: a one-page deck
report and, for a deck you're assembling, a pull sheet grouped by where
each card is (see "Deck lifecycle" below).

## What's here

```
mtg_dashboard/
├── run.py                            # cross-platform launcher — start here
├── run.bat                           # double-click on Windows
├── run.command                       # double-click on Mac
├── run.sh                            # run on Linux
├── schema.sql                        # full DB schema (DDL)
├── requirements.txt
├── dashboard.py                      # Streamlit entry point: grouped sidebar router (st.navigation)
├── pages/                             # one file per page; registered in dashboard_lib/nav.py
│   ├── 0_Home.py
│   ├── 1_Collection.py
│   ├── 2_Decks.py
│   ├── 3_Land_Probability.py
│   ├── 4_Deck_Editor.py
│   ├── 5_Collection_Editor.py
│   ├── 6_Card_Database.py
│   ├── 7_Commander_Game_Tracking.py
│   ├── 8_Workbench.py
│   ├── 9_Card_Lookup.py
│   ├── 10_Advisor.py
│   ├── 11_Goldfish.py
│   ├── 12_Binder.py
│   └── 13_Downloads.py
├── dashboard_lib/                     # shared library code behind the pages
│   ├── formatting.py                 # card-type/color/URL/filename helpers (no Streamlit dep)
│   ├── queries.py                    # read-only sqlite3+pandas queries (no Streamlit dep)
│   ├── probability.py                # hypergeometric draw math (no Streamlit dep)
│   ├── writes.py                     # card tags/deck/decklist/shortlist-and-history/collection/game write layer (no Streamlit dep)
│   ├── card_resolver.py              # find-or-fetch a card for "add a new card" flows (no Streamlit dep)
│   ├── moxfield_export.py            # Moxfield format — shared by the CLI script and the dashboard (no Streamlit dep)
│   ├── deck_printout.py              # one-page Letter-size HTML deck sheet, incl. the Turn 0 combo panel (Downloads page; no Streamlit dep)
│   ├── deck_export.py                # bulk deck exports for the Downloads page: mainboard/shortlist CSVs and the zip (no Streamlit dep)
│   ├── deck_sheet.py                 # builds one deck's printable sheet from the database; shared by the Decks and Downloads pages
│   ├── refresh.py                    # refresh Reserved List/Game Changer/legality/price by ID, then prune the collection (no Streamlit dep)
│   ├── binder.py                     # Binder candidates: stored cards passing the value / Reserved List / Game changer rules, binder.* settings (no Streamlit dep)
│   ├── game_form.py                  # Commander Game Tracking form resolution/validation (no Streamlit dep, Prompt Pass 7)
│   ├── db.py                         # per-session cached connection + "no DB yet" guard
│   ├── loaders.py                    # st.cache_data-wrapped versions of queries.py
│   ├── card_view.py                  # shared table/grid browser + filter UI
│   ├── goldfish.py                   # Goldfish deck payload, cost/mana parsing and page wrapper (custom component; JS/CSS in components/)
│   ├── deck_board.py                 # Moxfield-style Stacks view of a deck + its Shortlist (custom component; JS/CSS in components/)
│   └── nav.py                        # page registry: sidebar sections, titles, URLs, Home link cards
├── tests/                             # pytest suite on an in-memory DB (python -m pytest tests) — see tests/README.md
├── moxfield_exports/                  # created on first use — files saved by the command-line export scripts
├── static/                            # served by Streamlit at app/static/ — see static/README.md
│   └── image_cache/                   # created on first use — one .jpg per printing (sync_images.py),
│                                       # plus deck_covers/<deck_id>.png for custom deck thumbnails (Deck Editor)
└── scripts/
    ├── scryfall_lookup.py            # Scryfall API client (lazy fetch + cache) — also
    │                                  # reused directly by dashboard_lib/card_resolver.py
    ├── export_moxfield.py            # deck → Moxfield paste format (CLI; dashboard has this too)
    ├── export_moxfield_collection.py  # collection → Moxfield CSV import format (CLI; dashboard has this too)
    ├── refresh_card_data.py          # refresh Scryfall fields for existing cards (CLI; dashboard has this too)
    ├── copy_function_tags.py         # copy functional labels from strategy tags into the function tag type
    ├── sync_images.py                 # local image cache: download + prune
    └── move_image_cache.py            # one-time move of an old image_cache/ into static/ (run.py does it for you)
```

`dashboard_lib` is split deliberately: `formatting.py`, `queries.py`,
`probability.py`, `writes.py`, `card_resolver.py`, `moxfield_export.py`,
and `refresh.py` have no Streamlit import at all, so they can be (and
were) unit-tested directly against a plain sqlite3 connection without a
running dashboard.
`db.py`, `loaders.py`, and `card_view.py` hold the Streamlit-specific
caching and widgets.

## Setup

The export/sync scripts need exactly two third-party packages;
the dashboard itself additionally needs `streamlit`. Everything else used
is Python standard library. Install into whatever environment you're
managing yourself (conda, venv, VS Code's env picker, etc.):

```bash
pip install pandas requests streamlit
# or
conda install pandas requests streamlit
```

`requirements.txt` lists the same three, if you'd rather point a tool at
a file (`pip install -r requirements.txt` / `conda install --file requirements.txt`).

**Which script/page needs what**, if you want to scope an environment more
tightly:

| Script/page | pandas | requests | streamlit |
|---|:---:|:---:|:---:|
| `sync_images.py` | — | ✅ | — |
| `export_moxfield.py` | — | — | — |
| `export_moxfield_collection.py` | — | — | — |
| `refresh_card_data.py` | — | ✅ (via `scryfall_lookup.py`) | — |
| `copy_function_tags.py` | ✅ | — | — |
| `dashboard.py` + `pages/*.py` | ✅ | optional* | ✅ |

`pandas` is used by the dashboard, but not image sync or
either Moxfield export. `streamlit` is dashboard-only. Both Moxfield
exports are pure stdlib — no install needed at all for those two.

\* `requests` is only needed by the Deck Editor's and Collection Editor's
"add a card" forms (Mainboard/Maybeboard/Collection) and the Card
Database's "Card Data" tab's refresh button, and only when live network
access is actually required (a new card not already in your database, or
the refresh itself) — it reuses `scripts/scryfall_lookup.py` for those.
Everything else in the dashboard,
including editing cards you already have, works without `requests`
installed.

## Easiest way to run this: the launcher

The launcher (`run.py`) does **not** install anything or manage
environments for you — by design, so you stay in control of your own
conda/venv setup. It runs using whatever Python interpreter is currently
active when you launch it (prints which one at the top of the menu, so
you can confirm you're in the right environment), and checks each
action's specific dependencies right before running it — e.g. picking
"Export to Moxfield" never complains about pandas, since that action
doesn't need it. If something's missing for the action you picked,
it prints the exact `pip`/`conda` install command and stops, rather than
installing anything on its own.

It still checks you're on Python 3.11+ and gives a clear message (not a
raw crash) if not — that's a version check, not a package install, so
it stays regardless of how you manage dependencies.

You don't need to touch a terminal for day-to-day use — just make sure
your environment is activated first. Double-click:

- **Windows:** `run.bat` (uses the `mtg1` conda env's python directly at
  `%USERPROFILE%\miniconda3\envs\mtg1\python.exe`; no PATH or activation
  needed. Edit `MTG_PY` in the file if your env lives elsewhere)
- **Mac:** `run.command` (first time, right-click → Open, since it's
  unsigned — macOS will ask you to confirm once)
- **Linux:** `run.sh` from a terminal (`./run.sh`), or just `python3 run.py`

Opens straight into a menu:

```
1) Launch dashboard
2) Export a deck to Moxfield format
3) Export collection to Moxfield CSV
4) Sync image cache (download new + prune unused)
5) Refresh Scryfall card data (Reserved List/Game Changer/legality/price)
6) Exit
```

Nothing in the launcher rebuilds or overwrites `mtg_collection.db`. If the file
is missing, the menu shows only Exit — restore it from `backups/` (see below).

### Backups

`mtg_collection.db` is gitignored, so it needs its own safety net beyond a
file-level backup tool (which can copy it mid-write). `dashboard_lib/backup.py`
keeps consistent copies in `backups/` (also gitignored) using SQLite's online
backup API:

- **Daily** — the first time you launch the dashboard from `run.py` each day
  (also runs an integrity check first; a damaged database is flagged, with the
  newest good snapshot named, and no snapshot is taken). Newest 14 kept.
- **Manual** — menu option "Back up the database now". Newest 10 kept.
- **Before risky actions** — deleting a deck and pruning
  collection lots (at most one per action every 10 minutes). Newest 10 kept.

**Restoring:** close the dashboard, then copy the snapshot you want over
`mtg_collection.db` (delete any `mtg_collection.db-journal` next to it).
Snapshots are ordinary SQLite files, so you can also open one read-only to
compare before restoring. Launching the dashboard directly with
`streamlit run dashboard.py` skips the daily snapshot; use `run.py`.

To skip the menu and open the app directly, run `python run.py --dashboard`
(`run.bat --dashboard`, `./run.sh --dashboard` and `./run.command --dashboard`
work too). It exits with a message if there's no database yet.

If `requirements.txt` ever changes again, you'll need to install the new
package yourself into your active environment — the launcher won't do it
for you, in keeping with staying out of your environment management.

Option 1 launches the real Streamlit dashboard (`dashboard.py`, plus
everything under `pages/`) — make sure `streamlit` is installed (see
"Setup" above), and that `mtg_collection.db` exists.

The sidebar groups the pages into four sections (the list lives in
`dashboard_lib/nav.py`):

| Section | Pages |
|---|---|
| Browse | Home, Collection, Decks, Card Lookup, Downloads |
| Plan | Workbench, Advisor, Land & Color Probability |
| Edit | Deck Editor, Collection Editor, Card Database, Binder |
| Play | Commander Game Tracking, Goldfish |

The dashboard currently covers:
- **Downloads** (Browse → Downloads, `pages/13_Downloads.py`) — bulk export in one
  place. Choose all decks or a hand-picked list, tick which files you want
  (mainboard CSV, shortlist CSV, Moxfield text, printable deck sheet and pull sheet
  `.html`), press **Build download**, and get one `.zip` with a folder per deck.
  Below that: the Moxfield collection CSV and the Workbench buy list as text. This
  is the only place exports live; the Decks, Collection and Workbench pages no
  longer carry export buttons. CSV columns are Count,
  Name, Edition, Collector Number; the shortlist adds Status (idea/planned),
  Replaces and Notes. The zip is only built on the button press (the sheets embed
  card art), and changing the selection hides a stale download. Logic lives in
  `dashboard_lib/deck_export.py`; the sheet builder `dashboard_lib/deck_sheet.py`
  is shared with the Decks page.
- **Home** — headline counts, a link card for every page (grouped like the
  sidebar, with a one-line purpose each), a summary of pending Workbench
  work, a Binder line when stored cards qualify, and image-backed deck tiles (cover image if you've set one, else
  the commander's own card art); clicking a tile jumps straight to that
  deck on the Decks page below.

The deck-focused pages (Decks, Land & Color Probability, Deck Editor,
Advisor) remember one shared "current deck": pick a deck on any of them
and the others open on it too. Each also has links under its header to
jump to the same deck's other views.
- **Collection** — table or image-grid view (48 cards per page by default)
  of your full physical collection, with layered filters (color, type,
  rarity, set, location, foil, basic land, Game Changer, Reserved List,
  Showcase, Borderless, price, mana value), a deck-status toggle (In a
  deck / Not in a deck / Not in a deck OR another location), and
  multi-level "group by" breakouts. Every card links out to its Scryfall
  page from both views. An "✏️ Edit mode" toggle swaps the browser for an
  editable table of exactly the lots the sidebar filters currently show —
  change quantity, foil, location (a dropdown), date acquired, price paid,
  or source, or tick Delete, then save; only rows you actually changed
  are written. (Changing a filter before saving discards unsaved edits.) The Moxfield collection CSV (Full Collection
  or Owned NOT in a deck) is on the Downloads page (see "Moxfield export" below).
- **Decks** (still covers the old maybeboard — now the deck's Shortlist — via
  the Board toggle near the bottom) — pick any deck (or arrive pre-selected from a home-page tile)
  for a "Turn 0" summary: commander/partner, colors, bracket, interaction,
  tutors, win/loss record, deck value, and how many of its cards
  are physically sleeved in it; an optional custom cover-image thumbnail;
  win conditions/strengths/weaknesses; directly under that, optimized-mana
  summary, a Game Changers table showing Scryfall's category for each card,
  and a Reserved List table showing each card's
  current price; then themes, mana curve (grouped/colored W, U, B, R, G,
  Multi-color, Colorless), type breakdown, strategy tag breakdown; a
  **Combos** panel backed by Commander Spellbook (see "Commander Spellbook
  combos" below) with an "In this deck" / "One card away" split; then
  Top 10 Most Expensive (unit price plus what you actually paid for your
  copy, if logged) list (the Top 10 Saltiest card list that used to sit
  alongside it, backed by hand-maintained EDHREC salt data, was removed —
  see "EDHREC Salt Score" below); and an in-panel Moxfield export
  (copy-to-clipboard code box, or save a `.txt` file, mainboard-only or
  with shortlist). Below that, the same table/grid browser as Collection,
  scoped to Mainboard, Shortlist (ideas and staged swaps), or both at once.
- **Land & Color Probability** — per-deck hypergeometric draw math: the
  probability of lands showing up in your opening 7, an estimate of
  hitting your land drop each of the first 5 turns (plus the
  probability-weighted EXPECTED number of lands seen by each of those
  turns), the probability of having a mana source for each color in the
  commander's color identity at your opening hand and each of the first 5
  turns (own text-based parser, so "any color" lands like Command Tower
  count correctly even though their color identity is blank; optionally
  also counts nonland mana rocks/dorks that have a verified mana ability
  of their own — a same-colored nonland card with no mana ability never
  counts), a weighted mana-source-availability graph (expected source
  counts by category, turn-by-turn), a Commander Cast Probability engine
  (turns 1–10, compounding land-drop and color-source odds for your
  commander), and a per-card Cast Probability tool for any chosen
  mainboard card (opening hand through turn 8) that factors in that
  card's own mana value and colored pips — so two singletons with
  different costs show different curves, not an identical draw-odds line.
  Library size and land count auto-detect from the decklist
  (commander/partner excluded, since they live in the command zone, not
  the shuffled deck) but are editable if you want to test a hypothetical.
- **Deck Editor** — add, rename, and remove deck-level things directly, no
  CSV editing required:
  - **🃏 Board** (first tab) — edit the mainboard on the Stacks view: click a
    card for +1 / −1 / Remove / Move to Shortlist / Tags…, add cards from the
    bar above, watch the stats strip (count vs. 100, lands, average mana
    value, curve) and reverse the last edit with **↶ Undo**. Each edit is one
    rerun; undo adds its own history row rather than erasing the first.
    The **Shortlist rail** beside the stacks lists the deck's ideas, then its
    planned swaps, each with an availability badge worked out across *all*
    your decks (so two decks wanting your one copy show up here, unlike the
    Shortlist tab, which checks one deck at a time). **Swap in for…** on an
    idea dims the board; click the card to cut (Esc cancels) and the pair
    becomes a planned swap, with a ✂ badge on the card being cut. A planned
    swap can be **Unpaired** or **Applied** (asks for a second click: it moves
    collection copies and can't be undone). Apply does exactly what the
    Shortlist tab and the Workbench do. An idea can also be **Added** straight
    to the deck with nothing cut, and either kind can be **Dropped** (the row
    is kept in history; **↶ Undo** reopens it).
  - **Deck Info** — rename a deck (with an option to also update any
    `collection.location` rows that matched the old name, so "sleeved in
    this deck" tracking stays correct), edit commander/partner/colors/
    bracket/interaction/description/tutors, upload a custom PNG as
    the deck's cover image, edit Win Conditions/Strengths/Weaknesses (up
    to 3 ranked entries each), create a brand new deck from scratch
    (sidebar), or **permanently delete a deck** — removes its
    mainboard/shortlist and change history/card tags/themes, reassigns any collection
    Locations that matched its name back to the default "Box" storage
    location (Prompt Pass 13 — it used to clear them to blank instead),
    and detaches (rather than deletes) its rows in past games so the rest
    of that game's history stays intact. Requires typing the deck's exact
    name to confirm; cannot be undone.
  - **Themes** — add/remove main/sub themes per deck, picked from a
    master theme dropdown you manage (add/remove entries in an expander;
    removing one only changes what's offered, never touches existing
    per-deck assignments).
  - **Card Tags** — bulk-edit a whole deck's mainboard tags for any
    tag_type in one table (create new tag types on the fly, e.g. Rule 0
    categories). Each card's tags are picked from the labels listed under
    **Labels and definitions**, so add a new label there first. There's no
    deck-level tags feature — use the Deck Info tab's description/tutors
    fields for anything deck-wide instead.
    The tab also has **Suggest tags**, which asks the Advisor's model (Gemini
    by default) to propose tags for one layer from each card's type line and
    oracle text. Proposals open in a pop-up review table and nothing is
    written until you tick rows and press **Apply** (with an Undo). **Labels
    and definitions** sets each layer's allowed labels; a layer with none can
    **Propose a vocabulary** first. A card's first tag in a layer is its
    primary; the rest are secondary. See `docs/archive/TAG_SUGGESTIONS_PLAN.md`.
  - **Mainboard** — add a card (by name, or an exact set + collector
    number — resolves against your existing `cards` table first, falling
    back to a live Scryfall lookup only for a card the dashboard hasn't
    seen before), then bulk-edit quantities or remove cards in one table,
    same pattern as Card Tags. Adding a card to a deck that already runs
    it adds to its quantity. Every list edit — here, on the Board, or by
    applying a planned swap — also moves the physical copies the same way
    (see "Deck edits move the copies" below), and a pop-up names each copy
    that moved. Shortlist ideas move nothing until they're added or
    applied (a shortlisted card is still just under consideration). Every
    card added, removed, or changed in quantity here is also recorded in
    the deck's change history.
  - **Shortlist** (Workbench rework, Phase 1 — replaces the separate
    Maybeboard and Swap Manager tabs) — one place for everything you're
    considering for the deck, whether or not you own it. Add an idea,
    optionally naming the card it would replace; tick **→ Plan** to stage
    it as a swap (no retyping — the replacement it already names is
    enough); then apply the planned swaps. See "Deck shortlist and swaps"
    below for the full workflow.
- **Collection Editor** — manage the physical collection directly, no CSV
  editing required. Not deck-scoped — there's no "choose a deck" sidebar
  here, unlike Deck Editor. Import a marketplace purchase-order CSV to add
  every line item at once (each row resolved against your database, then
  Scryfall, by Set Code + Collector Number), or add a card by hand: the
  Location field is a controlled dropdown (Prompt Pass 13): a master list of
  standard storage locations you manage (an expander, "Box"/"Lands Box"
  seeded by default) unioned with every tracked deck's own name, so
  "sleeved in this deck" tracking can't drift from a typo. Type a card name
  for a suggestion list drawn from cards already in your database
  (refreshes once you finish typing or press Enter); pick one to get a
  second dropdown of every printing you already know about (set, collector
  number, price), or a "🔍 Check Scryfall for other printings" button to
  pull in printings you don't have locally yet. Add the exact printing
  along with quantity/foil/location/price/a real date picker for Date
  Acquired (defaulting to today)/source, or skip the suggestions entirely
  and enter a Set Code + Collector Number directly for a brand-new card
  (live Scryfall lookup, same fallback as Mainboard/Maybeboard above).
  Editing or removing *existing* lots lives on the Collection page's Edit
  mode instead, so you can filter and edit in the same view.
- **Card Database** — whole-database, card-name-keyed reference data, not
  scoped to any one deck, no CSV editing required:
  - **Game Changers** — read-only: every card in your database that
    Scryfall flags as a Game Changer, with Scryfall's own category
    (Disruption, Tutors, Resource Advantage, Permanent Fast Mana, Combo
    Pieces). Filter by ownership or category, and see how many copies you own
    and how many of your decks run each one. Nothing to maintain: run a Card
    Data refresh to follow Wizards' list changes. The Mana Tags tab, by
    contrast, is your own hand-kept list.
  - **Card Data** — re-fetches every card already in your database by its
    permanent Scryfall ID and refreshes its Reserved List flag, Game
    Changer flag, Showcase/Borderless flags, Commander legality, and
    price, leaving everything else alone. Afterward it
    also automatically prunes the collection: any non-basic lot with no
    assigned location and a quantity of 0/none is deleted, even if a deck
    lists the card (see *Cards you don't own* below). Same underlying logic (and same
    CLI-vs-dashboard sharing pattern) as Moxfield export — see
    `scripts/refresh_card_data.py` / `dashboard_lib/refresh.py`.
- **Goldfish** — pick a deck and play out its first turns alone, entirely in
  the browser: on the play or draw, London mulligan, click a hand card to
  play it and a battlefield card to tap it (a two-face card asks which face),
  next turn, commander tax, graveyard and exile, undo. **Mana available**
  shows what your untapped sources could make (`?` for a source whose output
  can't be read), a **✦** marks cards you could cast with it, and Search,
  Look at top and Draw cover tutors, scry/surveil and extra draws. A turn
  summary table under the log shows lands, mana available, mana value spent
  and what was cast each turn, plus the turn your commander came down. Nothing
  is saved and the page never writes to the database.
- **Commander Game Tracking** — log a game with up to 4 seats, each either
  a tracked deck (dropdown), a known opponent deck, or free text for a new
  one — Player works the same dropdown-or-free-text way — plus a win flag
  per seat and match notes; autofill for Player and Opponent's Deck is
  sourced from prior log entries (Prompt Pass 7). A logged game can also be
  edited in place, not just deleted and re-entered. Submitting is blocked
  unless exactly one winner is picked and every seat with any info at all
  has a resolvable deck. Two tabs: "Log & manage games" (the form, an
  actual rendered game history — not a raw table — and Edit/Delete
  pickers) and "Player & deck stats" (win-rate comparisons by deck and by
  player, a multiplayer ELO rating per player, and a head-to-head
  win-rate matrix). No "Game #" is tracked or shown anywhere — entries are
  always ordered by date, then game_id as a same-day tiebreaker. Player
  name is new as of Phase 2 — games logged before it existed simply don't
  count toward anything scoped to player (by-player win rate, ELO,
  head-to-head).
- **Workbench** — every deck's pending work in one place. The Deck
  Editor's Shortlist tab answers "what's planned for *this* deck"; nothing
  answered "what's planned at all", so swaps staged across ten decks sat
  invisible behind pick-a-deck. A selector at the top picks one of four
  sections, each label carrying its live count (only the chosen section
  renders, and it stays chosen after a save):
  - **📋 Shortlist**
    - **Conflicts** (shown only when there are some), because they're the
      rows that *can't all* succeed: two or more open changes wanting one
      card, between them wanting more copies than are free in storage.
      Tick **Keep** on the deck that wins and the rest are dropped (kept in
      History, restorable).
    - **Planned changes, by deck** — the same table as the Shortlist tab,
      with Apply checked / Apply all per deck. Quantity is read-only here
      on purpose: changing how many cards a swap cuts wants the Shortlist
      tab's mainboard context to decide safely.
    - **Ideas needing a decision** — every idea flagged for review, across
      all decks, so the decisions happen in one sitting.
  - **🛒 Supply & buy**
    - **Contention** — demand vs. supply per card, counting *mainboard*
      usage (`deck_cards`) as well as the shortlist queue, so a card that's
      simply over-subscribed across decks still surfaces. "Drop from deck
      N" removes it from that deck's real mainboard (logged to history like
      any hand edit, via `writes.remove_deck_card`).
    - **Needed by decks** and **Ideas** — the buy list, one row per card,
      grouped across decks so wanting one card on three shortlists prices it
      once, under the most specific of four reasons: on a deck's list with
      no copy anywhere, or from a **Buy** add (*awaiting*), a Shortlist row
      marked **Buy** (*chosen*), a Contention shortfall, or an open idea
      with zero owned copies. The first three are needed by decks and
      totalled together; ideas are maybes, so they sit in a collapsed section
      outside that total. **Bought** records a purchase for a row's deck
      (see *Planned buys* below). Exportable as plain text, with both totals.
  - **📦 Physical**
    - **Unlocated lots** — editable, priciest first. Pick a Location per
      row, or tick rows and choose one Location for all of them; one Save.
    - **Decks: list vs. physical** — every deck's gaps in one cross-deck
      table (filter by deck; brewing / dismantled decks hidden unless
      toggled on): *Missing* (in the mainboard, no copy sleeved in the deck)
      and *Extra* (sleeved in the deck, not on its list), each saying where
      the copies actually are (a box, another deck, no location, not
      owned). Tick **Fix** to move them — Missing pulls copies in the order
      listed (storage before another deck, splitting a lot when only some
      copies move), Extra goes to **Put away in** (blank = Lands for a land,
      otherwise Box). Lot-only moves; no list changes. A collapsed **Build
      status by deck** table shows each deck's % sleeved.
  - **🏷️ Tags** — non-basic mainboard cards with no card tag of any type,
    one deck at a time (most untagged first). The Tags cell is a dropdown
    of the tags that deck already uses, and accepts new ones.

  The availability column here is **queue-aware**: one allocation pass
  over every open change claims your actual copies in a fixed order
  (`queries.plan_availability`), so the second plan wanting your single
  Blood Crypt is told which earlier change took it. The per-row check it
  replaced answered each row against current database state and so told
  both of them "available in storage" — true of either alone, impossible
  together. The Shortlist tab calls the same function with one deck's
  rows, so the two views can't disagree.
- **Deck history, comparison and tile strips** (Phase 5):
  - The **Decks** page has a collapsed **🕓 Changes** section: every applied
    and dropped change for the deck, newest first (hand edits to the
    mainboard included — they're logged as applied rows too), with the
    deck's game record between changes. Games are matched by *day*, and a
    game on the day of a change counts toward the older list, since a date
    can't say which side of the change it fell on. Dropped changes never
    split a period — rejecting a card doesn't change the deck.
  - **📊 Compare all decks** sits under the deck tiles on the Home page: one row per
    deck (bracket, interaction, avg CMC, value, W-L, Game Changers, combos,
    planned, ideas, build %), sortable by column header. *Combos* is blank,
    not 0, for a deck never checked against Spellbook. Avg CMC excludes
    lands (including MDFC land faces), like the mana curve.
  - **Home tiles** carry a status line under each deck name —
    `9 planned · 18 ideas · 1-2` — plus `N% built · 3 of 83 sleeved · 52 to buy`
    while a deck isn't fully sleeved (*to buy* is the cards you own no copy
    of), and a Workbench summary line sits above the grid. Both read
    `queries.deck_comparison()`, so the tiles and the matrix can't disagree.
- **Card Lookup** (Phase 3) — one card, everything about it: price/rarity
  from a representative printing, every owned lot, every deck it's
  mainboarded or shortlisted in, and its recent applied-change history.
  Matched by `oracle_id` (`queries.card_lookup`) so two printings of one
  card, or either face of an MDFC, roll up into a single answer — no other
  page does this; the Collection/Decks/Workbench pages are each scoped to
  one slice (lots, one deck, the open queue) rather than one card.

Not yet in the dashboard: the Proxy flag on the Turn 0 panel (see "Open
items" below) and a discovery view of the *full* official Game Changers
list (owned vs. not-yet-owned — the Game Changers tab only shows cards
already in your database). Those remain later-phase work. (Printable
output is no longer on this list: the deck sheet and the brew pull sheet
both ship as self-contained HTML you print or save as PDF from a browser.)

### The database is the source of truth

The old one-way CSV migration has been removed from the tool, so nothing can
wipe and rebuild `mtg_collection.db`. Manage decks, card tags,
mainboard/shortlist, themes, and the collection directly in the dashboard's
Deck Editor and Collection Editor pages. To bring in a list from Moxfield, use
Deck Editor → **Import a Moxfield list** (see "Moxfield import" below).

### Schema changes: additive upgrades on connect

The schema still needs a way to grow occasionally without wiping your database.
`dashboard_lib/queries.open_connection()` — the one function everything
else connects through — checks for a short list of expected
columns/tables/views on every connect and applies a plain `ALTER TABLE`
or `CREATE TABLE`/`CREATE VIEW` if one's missing, then moves on. It never
touches existing rows, never drops anything, and is a no-op once a
database is current, so it's safe to run on every launch. This is how
`is_reserved` reached your existing database without a rebuild (Prompt
Pass 1), and how the Phase 2 additions below did the same:
`cards.is_showcase`/`is_borderless`/`edhrec_salt`,
`decks.cover_image_path`, `game_participants.player_name`, plus two new
tables (`theme_catalog` and, since retired, `game_changer_category_catalog`)
that got seeded — once, the first time they were created on your database —
from whatever was already in `deck_themes`, so your existing theme
assignments showed up as dropdown options immediately rather than starting
from an empty list. Any future schema addition would
follow the same pattern (see `_SCHEMA_UPGRADES` / `_SCHEMA_TABLE_UPGRADES`
/ `_SCHEMA_VIEW_UPGRADES` in `queries.py`).

The same path added `deck_changes` — the unified idea → planned → applied
change lifecycle described under "Deck change lifecycle" below — seeding it
from your existing maybeboard and swap-queue rows on first connect, so
nothing had to be retyped.

## Game Changers and Reserved List — pulled straight from Scryfall

`cards.is_game_changer` and `cards.is_reserved` are both pulled straight
from Scryfall's own official fields (`game_changer` and `reserved`) at
fetch time — no manual list to maintain for either one. "At fetch time"
matters: once a card is in your database, its flags stay whatever they
were when you last fetched it — they don't silently update on their own.
If WotC revises the Bracket list or adds to the Reserved List later, your
existing cards won't reflect that until you use the **Card
Database page's "Card Data" tab** (or `scripts/refresh_card_data.py` from
the command line), which re-fetches every card by its permanent Scryfall ID
and updates just these fields — Reserved List, Game Changer, Commander
legality, and price — without touching anything else. Worth running
occasionally as general upkeep.

Each Game Changer's subcategory is Scryfall's `game_changer_category`,
stored in `cards.game_changer_category` by the same fetch and refresh
(`combo`, `fastmana`, `disruption`, `advantage`, `tutor`; shown as Combo
Pieces, Permanent Fast Mana, Disruption, Resource Advantage and Tutors by
`dashboard_lib/brackets.py`). The hand-kept `game_changer_tags` table this
replaced (Dec 2026) is gone: the schema upgrade drops it (and the old
category catalog) from existing databases. A card Wizards removes from the list loses its flag
and category on the next refresh, and the refresh summary names it ("No
longer a Game Changer"); one that was just added shows up as newly flagged.

There's no equivalent custom sub-categorization for the Reserved List —
Scryfall's boolean is the whole story there, shown per-deck on the Decks
& Maybeboard page's Turn 0 panel and filterable on the Collection page.

Query a deck's Game Changers with their categories:

```sql
SELECT card_name, category
FROM deck_game_changers dgc
JOIN decks d ON d.deck_id = dgc.deck_id
WHERE d.name = 'Vilis, Blood ATM';
```

## Commander brackets

`decks.bracket` is your own 1–5 score (0 or blank = not set). The rules for
each bracket live in `dashboard_lib/brackets.py`, from Wizards' Dec 14, 2026
update, and drive the advisor's warnings and the names shown in the Deck
Editor, Decks page and deck sheet:

| Bracket | Game Changers | Fast-mana Game Changers | Two-card combos |
|---|---|---|---|
| 1 Exhibition | none | none | no |
| 2 Battlecruiser | none | none | no |
| 3 Clash | up to 3 | none | no |
| 4 High-Power | up to 6 | up to 3 | yes |
| 5 Unlimited | no limit | no limit | yes |

The limits are advisory (a warning on an advisor suggestion, never a block).
Not modelled: "no mass land denial" and "no more than one extra turn", which
can't be read reliably off a card list. When Wizards revises the rules, edit
`BRACKET_RULES` there; the list of Game Changers needs no edit (see above).

**Bracket floor.** Under a deck's bracket, in the Deck Editor and on the
Decks page, a caption shows the *floor*: the lowest bracket the deck's
current cards fit, with the reason ("4 · High-Power, because 1 fast-mana Game
Changer (limit 0) doesn't fit bracket 3"). It is shown even when no bracket
is set, as a suggestion, and it is a minimum only: cards can't show that a
deck is more powerful than its list. Counts are Game Changers, fast-mana ones
(Scryfall's category) and two-card combos from the cached Commander
Spellbook results; a deck never synced with Spellbook says its combos weren't
counted. When a set bracket is below the floor, a warning names what is over.
In the Deck Editor, a toast also appears when a render finds the deck worse
than the last one in the session (a new Game Changer, fast mana or combo, or a
higher floor), whichever way the cards changed. The deck printout has none of
this.

## Optimized mana sources

The `mana_tags` table holds (Fast, Dual, Shockland,
Fetch, Ritual, Mana Doubler, Medallion, Moxen, etc.) — static and
name-keyed, no Scryfall calls needed. As of Prompt Pass 12, it also has an
in-dashboard editor — the Card Database page's **Mana Tags** tab, with a
master-catalog + bulk-edit pattern (a `mana_tag_catalog` table backs the
tag dropdown),
plus a card-name search to assign a first-ever tag to any card in the
database (mana_tags has no Scryfall-derived source, so nothing else
seeds a brand-new candidate card). Reconstructs the
old "Optimized Mana" PDF footnote dynamically, per deck:

```sql
SELECT tag, cards FROM deck_mana_tag_summary dmts
JOIN decks d ON d.deck_id = dmts.deck_id
WHERE d.name = 'Vilis, Blood ATM';
-- Fast          | Sol Ring
-- Mana Doubler   | Bubbling Muck, Nirkana Revenant, Magus of the Coffers, Cabal Coffers
-- Medallion      | Jet Medallion
-- Ritual         | Dark Ritual
```

## Deck shortlist and swaps

The Deck Editor's **Shortlist** tab (Workbench rework, Phase 1) replaced
the separate Maybeboard tab and Swap Manager tab (Prompt Pass 13) — they
were two halves of one workflow, a card you're considering and the swap
that would bring it in, and moving between them meant retyping a card name.
It's deck-scoped, backed by the `deck_changes` table (see "Deck change
lifecycle" below), and has four parts:

1. **Add an idea** — by name or exact set + collector number, resolved the
   same way as the Board's add bar (local `cards` table first, a live
   Scryfall lookup for a card the dashboard hasn't seen). An idea can be a
   card you don't own, and doesn't have to name what it would replace yet.
2. **Ideas** — a table with each idea's availability (not owned / in
   storage, and where / sleeved in this deck / only in another deck), its
   price, the mainboard card it would replace (a dropdown), a Review flag
   and notes. Tick **→ Plan** to stage it as a swap, or **Drop** to reject
   it, then save. Planning needs a card in *Replaces*; if you haven't
   picked one you're told, and the idea stays an idea.
3. **Planned** — the staged swaps, each with live inventory availability
   for the card being added and an editable quantity. Apply the ticked
   ones, or all of them. Applying updates this deck's mainboard AND moves
   the copies exactly as a hand edit would (see "Deck edits move the
   copies" below): the replaced card's copies sleeved in this deck go back
   to "Box", and the added card is sleeved here from storage, or goes on
   the buy list if you own no free copy. A planned swap
   whose cut card has already left the mainboard is refused rather than
   applied, since it would add a card without removing one. A warning
   appears if applying everything would change the deck's card count: a
   swap replaces the cut card's *whole row*, so cutting a basic that's in
   the deck ×5 for one card removes all five — set Qty to match.
4. **History** — what you applied, what you added or removed on the
   Board, and what you dropped, newest first. A dropped idea can be
   restored.

Dropping is deliberate: a rejected idea is kept rather than deleted, so a
card that lost last month isn't re-evaluated from scratch.

Nothing touches `deck_cards`/`collection` until you apply a planned swap,
and the whole list lives in the database, so it survives closing the
dashboard.

One limit worth knowing: each row's availability is checked on its own, so
if two planned swaps (in this deck or different ones) both want your single
copy of a card, both will read "available". Checking them against each
other is the next phase of the Workbench rework (see `docs/archive/IMPLEMENTATION_PLAN.md`).

## Deck change lifecycle

The maybeboard, the swap queue, and "what did I change in this deck last
month" turned out to be the same row at three points in its life, so as of
the Workbench rework they share one table, `deck_changes`:

| Status | Means | Previously |
|---|---|---|
| `idea` | a card you're considering for a deck — owned or not, paired with a cut or not | the `maybeboard` table |
| `planned` | paired with a card to cut and staged to execute; nothing written yet | the `deck_swap_queue` table |
| `applied` | executed against `deck_cards`/`collection`; immutable history | *nothing — it was lost on apply* |
| `dropped` | considered and rejected, kept on purpose so it isn't re-evaluated from scratch | *nothing — it was deleted* |

This is what lets an idea become a staged swap in one click without
retyping a card name, lets pending work across every deck be seen in one
place, and gives each deck a real change history to line up against its
win/loss record.

Hand edits are in that history too: adding or removing a card on the Board
logs an `applied` row, and so does a quantity change
(Swamp ×4 → ×5), logged as the difference with a note like
`quantity 4 → 5` so it doesn't read as a new card joining the deck.

The superseded `maybeboard` and `deck_swap_queue` tables are deliberately
left in place and untouched as a frozen pre-rework backup, per the
additive/non-destructive schema policy above — nothing reads or writes them
any more. See `docs/archive/IMPLEMENTATION_PLAN.md` for the phase-by-phase plan and
`schema.sql` for the full table comment.

## Deck edits move the copies

Since [docs/archive/EDIT_FLOW_PLAN.md](docs/archive/EDIT_FLOW_PLAN.md) Phase 1, changing a deck's
list moves the physical copies right away, the same way wherever you make
the edit: the Board (+1, −1, Remove, Move to Shortlist, Add to deck,
Apply), the add bar, applying planned swaps on the
Shortlist tab or the Workbench, and the Workbench's contention "Drop".

- **A card joins (or goes up in quantity):** copies already sleeved in the
  deck count first; then free copies in storage, biggest lot first (a lot
  of 3 is split if only one is needed); then, for whatever is left, the
  buy list: no lot is made for a card you don't own. Auto never takes a copy
  sleeved in another deck — only choosing that deck does (below).
- **A card leaves (or goes down):** the copies the list no longer needs go
  back to "Box". A deck that was never fully sleeved keeps what it still
  needs, and swapping one printing for another of the same card moves
  nothing.
- **Basic lands are generic.** Plains, Island, Swamp, Mountain, Forest,
  Wastes and their Snow-Covered versions need no collection copy, and adding
  or cutting one never pulls a copy from storage or puts one back, even if
  you track a lot of Swamps (it just stays where it is). There's no "Comes
  from" or "to…" choice for one, it's never "not owned", short, to buy or to
  pull, and the edit still shows in the deck's History and in Card Lookup's
  move log ("basic land supply → Prosper").
- **Brewing decks** change their list only — nothing is pulled out of the
  decks you're playing while you plan a new one. **Dismantled decks** never
  pull a copy back in, but a copy still physically in the deck does come
  out when its card is removed (that's what applying a dismantle does).

A pop-up names every copy moved: a toast for one or two
(*"Sol Ring: Box → Prosper"*), a dialog grouped by from → to for more.
The Board's **Undo** puts each copy back exactly where it came from; a
card that only went on the buy list has no lot to undo.
Because hand edits now keep the collection in step, the Workbench's
Reconcile only shows real drift.

### Choosing where a copy comes from, and where it goes

Since [docs/archive/EDIT_FLOW_PLAN.md](docs/archive/EDIT_FLOW_PLAN.md) Phase 2, "Auto" is the default
rather than the only choice.

- **Comes from.** The add bar (Board tab), the Shortlist's
  *Add an idea* form and its Ideas / Planned tables have a **Comes from**
  picker: **Auto** (the rule above) or a storage Location. Once the typed card
  is in your database, only Locations that hold a free copy are offered, with
  counts; the first option says what Auto would do right now. On the Board,
  an idea's **Add** and a planned swap's **Apply** open a "taking it
  from…" menu when there's a choice (picking from it also confirms the
  Apply). An idea saves its choice, shows "from Lands Box" on the Board, and
  uses it when applied.
- **Goes to.** The Mainboard save has **Removed copies go to** (default Box),
  the Planned table has **Cut goes to**, and the Board's card menu has **−1
  to…** and **Remove to…** (they're left out for a brewing deck, where no copy
  moves).
- **A Location that can't supply the copy refuses the edit** with the
  reason and changes nothing; it never falls back to the buy list. A deck
  isn't a storage Location — pick it as the deck the card comes from instead
  (next section).
- **History records the choice** ("from Lands Box", "to Binder") on the
  Decks page History tab, Card Lookup and the Shortlist History table. A
  Workbench verdict of 📍 means the idea's chosen Location has run out
  while another still has a copy. A brewing deck remembers its picks without
  moving anything, and other plans can't promise the copy it picked.

### Planned buys

Since [docs/archive/EDIT_FLOW_PLAN.md](docs/archive/EDIT_FLOW_PLAN.md) Phase 4, the last **Comes from**
choice is **🛒 Buy**: the card goes on the deck's list (or an idea / planned
row) now, and **no collection copy is made or moved**. It's allowed even when
you own copies elsewhere — keep Gisa's, buy a second.

- **Workbench → Needed by decks** shows it until a copy is sleeved in that
  deck. **Bought** makes the lot for the printing you actually bought: it
  starts on the deck's listed printing, any known printing can be picked, or
  type a set and number. Quantity defaults to the number still short; foil,
  price paid each and the Location are yours to set (the deck's sleeves by
  default, or a storage box). When the copy goes into the deck as a different
  printing, the deck's list moves to it too. A Buy idea goes back to Auto when
  bought in full, so applying it later finds the copy already there.
- **Collection Editor → order import**: after an import, copies of a card a
  deck is waiting on are offered *"Sleeve Sol Ring ×1 into Prosper"*, ticked
  by default for the first deck wanting it (two decks wanting one copy are
  both offered; only the first is ticked). Nothing moves until you press the
  button; other lots import as always.
- **Board**: a card on the list from a Buy add with no copy yet carries a 🛒
  *buying* badge (not the ✗ "Not owned" one — that means no decision made),
  and a Shortlist row marked Buy reads 💳 *buying*. It claims no copy, so it
  never blocks another deck's plan. Add / Apply open a menu with Buy last.

### Taking a card from another deck

Since [docs/archive/EDIT_FLOW_PLAN.md](docs/archive/EDIT_FLOW_PLAN.md) Phase 3, **Comes from** also
lists your other decks that run the card (*"Deck: Gisa — 1 sleeved"*).
Taking it from Gisa changes Gisa's list too, so both decks show it.

- **Right away** (the add bar, or an idea's **Add** on the Board): it asks
  first (*"This also takes Sol Ring out of Gisa's list"*; on the Board, a
  second click). Then the card leaves Gisa's list, joins this one, and
  Gisa's copy moves straight from Gisa's sleeves into this deck — no stop in
  the Box. Both decks get a history row ("to Prosper" / "from Gisa"). The
  Board has no Undo for it, since it changed another deck.
- **Staged** (a Shortlist idea or planned change with Comes from = a deck):
  this deck gets the idea, and Gisa gets a matching planned removal — the
  copy is promised. Gisa's Board shows the card with a **→ Prosper** badge
  and lists it under **Leaving** in the rail (**Keep here** cancels the
  take). Applying either side applies both, Gisa's first; dropping either
  drops both; the Workbench shows the pair as one row, *"Sol Ring: Gisa →
  Prosper"*, under the deck getting the card. An idea can be planned
  without naming a card to cut — the card it brings comes with its own
  removal.
- **Into a brewing deck** the card joins the brew's list at once, but
  Gisa's list and sleeves stay as they are: Gisa's side waits as a planned
  removal until the brew is built (or you apply it from the Workbench).
  Taking the card back off the brew's list cancels the promise.
- **What's refused, with nothing written:** a deck that doesn't run the card
  (or not that many), a dismantled deck taking cards, a second take of a
  card that's already promised elsewhere, and — for a deck that isn't
  brewing — a donor whose copy isn't recorded as sleeved there (mark it
  with the Workbench's Reconcile first). A deck can promise one card to one
  other deck at a time.
- **Everywhere else agrees:** other plans wanting that copy show it as
  promised (⚠️ claimed), the Conflicts section counts a promised copy as
  supply, and Card Lookup lists **Pending moves** (*"Gisa → Prosper"*). A
  dismantle's transfers are takes too, so they read "from Vilis" and
  apply or drop as pairs.

## Cards you don't own have no collection row

A card you don't own never appears in the Collection and never counts as a
copy you could sleeve. It lives in `cards`, and a deck's list or an idea
points at it there; when a deck lists it with no copy anywhere, it goes on the
Workbench buy list by itself. (Before this, Auto made a "starter lot" with no
quantity or Location for such a card, which looked like a copy.)

- **Unowned means** no quantity (blank or 0) **and** no Location. Either one
  filled in is a copy; with a Location and no quantity it counts as one.
  Basic lands are exempt from every rule here.
- **A new lot needs a quantity or a Location.** Adding one with only one
  fills in the other (quantity 1, or Location "Box") and says so; with
  neither it is refused. An edit that would blank both on a real lot is
  refused, and so is a bulk save containing one, which then writes nothing.
  An order import is left as it is: its lots keep no Location until you
  set one, in the Workbench's Unlocated lots.
- **Card Database → Card Data → Clean up** lists *Blank lots* (with the deck
  or idea holding each), which you can delete after ticking the confirm box;
  a backup is taken first and nothing is deleted if it fails. Two read-only
  lists show lots with a quantity but no Location, and with a Location but no
  quantity, for you to fill in. The Card Data refresh deletes any blank lot
  that turns up later.
- **A deck missing cards doesn't read as done:** its Home tile and Build Plan
  show how many copies are sleeved and how many you still have to buy.

## Every copy has a history, and collection edits flow back to decks

Since [docs/archive/EDIT_FLOW_PLAN.md](docs/archive/EDIT_FLOW_PLAN.md) Phase 6 the collection side is
tracked too, so the answer to *"where did my Blood Crypt go?"* is on one page.

- **The move log.** Every change to a lot — adding or importing one, moving
  it, editing its quantity or Location, deleting it, a deck's deletion
  sending its cards to Box, and all of Phase 1's
  deck-edit moves — writes a row to the `collection_moves` table: the card,
  how many, where from and to, when, and why (deck edit, applied change,
  reconcile, dismantle, collection edit, import, deck deleted),
  plus the deck change behind it when there is one. A blank side means no
  copy there: "new copy record" going in, "deleted" going out. Renaming a
  deck logs nothing (a relabel moves no copy), and old entries keep the name
  the deck had then. The log starts empty; moves before it existed aren't
  known. **Card Lookup → History** shows it ("Where copies went") beside the
  card's deck-list changes.
- **Collection edits that touch a deck ask first.** Save an edit on the
  Collection page, an order import or a hand add on the Collection Editor, or
  an "Assign selected to" on the Workbench that moves copies into a deck's
  Location (or out of one, or deletes or shrinks a lot sleeved in one), and a
  dialog asks, deck by deck: **Also update Gisa's list** (the card is added
  or taken off, with a history row noting it followed a collection edit) or
  **Just the collection** (the save stands as a records correction, and the
  Workbench's Reconcile shows the gap as before). Nothing moves a second
  time — the lot was already moved by your save. Closing the dialog without
  answering is the same as "just the collection". A save that touches no
  deck shows no dialog, and basic lands never ask.

## Deck lifecycle: brewing and dismantling

Two things the dashboard had no concept of until the Workbench rework's
last phase: **building a deck whose cards are still elsewhere**, and
**taking a deck apart to feed another one**. Before this, a brew was
indistinguishable from a broken deck, and dismantling meant
`delete_deck()` — which dumped every lot into "Box" and threw away the one
thing you actually wanted to know: which cards should go straight into the
next deck.

### `decks.build_state` — the one bit that had to be stored

| Value | Means |
|---|---|
| `NULL` | a normal built deck (every deck starts here, so nothing needed a backfill) |
| `brewing` | the list exists, the cards are still elsewhere |
| `dismantled` | taken apart — list and change history deliberately kept |

Build **completion** is *not* stored. It's derived as "share of the
non-basic mainboard physically located in this deck" (the same number
Reconcile reports), so it self-corrects as you sleeve cards instead of
rotting. But *intent* isn't derivable — a deck at 4% located could be a
brew in progress or a built deck whose Locations were never recorded — so
intent is the only part written down.

This is **not** a revival of the `is_active`/`successor_deck_id` columns
removed earlier in the rework. Those encoded a permanent active/retired
axis; this is a transient build-workflow flag that "Mark as built" clears
back to `NULL`.

### Build Plan (Decks page)

For any deck, and open by default for one marked `brewing`: where every
non-basic copy the list needs would come from, in the order you'd work it.

```
🔨 Build Plan — 83 non-basics · 4% sleeved

  ✅ Already sleeved here        3
  📦 From the box               13     [pull sheet: Downloads page]
  ❓ Owned, location unknown     54     → Reconcile
  🃏 From another deck          13
       Tuvasa, Prequel to Threevasa   6   ⚠ leaves Tuvasa 6 short
       Wulfgar, the Pain-Harmonicon   3   ⚠ leaves Wulfgar 3 short
       Marchesa Thatcher              2   ⚠ leaves Marchesa 2 short
       Nalia, Bring your +1 to the Party  2   ⚠ leaves Nalia 2 short
  🛒 Not owned                   0     → buy list
```

**Every needed copy lands in exactly one bucket.** That's the point, not a
detail: a card with one lot in the box *and* one sleeved in another deck is
one requirement, and counting it as both "in the box" and "in deck X"
would double-count it. Copies are claimed from storage first, and only the
genuine shortfall is attributed to a donor deck — so the buckets always
sum to the deck's non-basic count.

The **donor-impact warning** is the part that exists nowhere else: pulling
six cards out of Tuvasa silently breaks Tuvasa, and the plan says so before
you sleeve anything. It counts only copies the donor's own list actually
runs — raiding a leftover lot sitting in a deck that no longer plays the
card costs that deck nothing, and is reported as such.

**Printable pull sheet** — a checklist grouped by *where each card is*
rather than by card type, because you work the box in location order. One
walk through storage collects everything. It's a sibling of the deck sheet
(`build_pull_sheet_html` next to `build_deck_printout_html`), not a flag on
it: different document, different ordering, different job. Unlike the deck
sheet it flows across as many pages as it needs — clipping an 85-card list
would defeat the entire purpose.

**🔨 Build it** (here, and on the Deck Editor's Board while brewing) makes
every move a brewing deck has been waiting on, after a preview of each one:
a card another deck promised moves from that deck first, then each listed
card is pulled from the source it chose (a storage Location, or Auto — the
biggest free lot). Buy cards stay on the buy list; a card that can't be
pulled (not owned, a Location that ran dry, a donor with no copy recorded)
is listed with the reason and left to pull. Auto never makes a new copy
record here. Each source group has its own **Pull this group** button; a
partial build leaves the deck brewing, and the flag clears once nothing is
left to pull but Buy cards. **I'll sleeve them myself** (in the Build it
dialog) clears the flag without moving anything — Reconcile keeps listing
the cards until they're sleeved.

### Dismantle (Deck Editor → Deck Info, beside Delete)

```
🔧 Dismantle this deck — Vilis, Blood ATM        74 cards sleeved · $431

Feed into:  [ Gisa, Zombie Gardener ▾ ]    Everything else goes to: [ Box ▾ ]

  ↔️ Direct transfer (9)   in both lists — move card-to-card, skip the box
  📦 Back to Box (65)      on this deck's list only
  🧹 Sleeved here, not on the list (0)   leftovers of past swaps
  🔎 Gisa would still need (N)           → box / other decks / buy list

  [📋 Stage as planned changes]  →  review and apply on the Workbench
```

**This needed no new tables.** A dismantle is a batch of `deck_changes`
rows — removals against the source, adds against the target — and that one
decision buys everything:

- the allocator already refuses to promise one copy to two decks;
- it stages as `planned` and previews before anything is written, exactly
  like every other change;
- it lands in **both** decks' change history automatically.

A direct transfer moves the physical lot source → target in one step, with
no stop in the box: the removal row carries a destination
(`deck_changes.dest_location`), which is what the new column is for. Rows
name the printing belonging to *their own* deck's list, since the sleeved
lot's printing, the source list's and the target list's can all differ.

Only copies the target can **use** transfer. A target already holding its
copy needs nothing, so overlap is not the same as demand — feeding a
fully-sleeved deck correctly transfers nothing.

`delete_deck()` keeps its old meaning for a deck that's genuinely gone.
Dismantling is the other path: **deleting destroys the record, dismantling
keeps it**, so you can see what the deck was and rebuild it later.

## Collection Location — now a dropdown

`collection.location` is still free text at the schema level (a box
label or a deck's own name — see schema.sql's comment on the column),
but as of Prompt Pass 13 the Collection Editor and the Collection page's Edit mode no longer let you
type it freely. A new `location_catalog` table holds your standard, non-deck
storage locations (seeded with `"Box"` and `"Lands Box"`, manage the rest
in the Collection Editor's "⚙️ Manage the master Location list" expander); the
dropdown offered everywhere Location is set or edited is that catalog
unioned with every currently tracked deck's own name. Deleting a deck
now **reassigns** any collection rows whose Location matched it back to
`"Box"` (previously this cleared them to blank) — the cards still
physically exist, they've just come out of a deck that no longer exists.

## Banlist / legality check

`cards.commander_legal` is populated straight from Scryfall's legalities
data when it's fetched. Quick check for anything illegal in a deck:

```sql
SELECT d.name AS deck, c.name AS card
FROM deck_cards dc
JOIN decks d ON d.deck_id = dc.deck_id
JOIN cards c ON c.scryfall_id = dc.scryfall_id
WHERE c.commander_legal = 0;
```

## Moxfield import

Deck Editor → sidebar → **📥 Import a Moxfield list**: give the new deck a name,
paste a list copied from Moxfield (`1 Sol Ring (C21) 263`, `1x Sol Ring`, with
optional `Commander` / `Mainboard` / `Sideboard` / `Maybeboard` headings and
`//` comment lines), and it creates the deck with every card on its **Shortlist**
as an idea. A Commander section fills in the deck's commander (and partner).
Nothing is added to your collection or to the deck's real list, so the Workbench
buy list and the Shortlist show what the list would take from your cards and
what you'd have to buy. Cards are matched to the exact printing when the paste
names one (looked up on Scryfall if the database has never seen it), otherwise
by name; lines that can't be found are listed after the import and the rest are
still imported. Logic lives in `dashboard_lib/moxfield_import.py`.

## Moxfield export

There are two, separate Moxfield export features: a **deck** paste-format
export (one deck's list at a time) and a **collection** CSV export (your
whole collection, or a subset, as an importable .csv). Both share the
same CLI-vs-dashboard pattern via `dashboard_lib/moxfield_export.py`, so
neither can drift from the other.

### Deck export

**In the dashboard** (Downloads page → Decks → "Moxfield text (.txt)"): one
`.txt` per chosen deck inside the zip, optionally with the shortlist (ideas and
staged swaps) as a separate `// Maybeboard` section (the file is then named with
" (with maybeboard)" appended).

**From the command line**, same output, same underlying formatting logic:

```bash
python export_moxfield.py --list                              # see all deck names
python export_moxfield.py "Raktres, Lord of Discounts"         # print to stdout
python export_moxfield.py "Raktres, Lord of Discounts" -o raktres.txt --maybeboard
```

Output format:
```
1 Combustible Gearhulk (C21) 163
1 Birgi, God of Storytelling // Harnfel, Horn of Bounty (KHM) 129
```

Uses the exact printing you own wherever possible (see step 4 above).

### Collection CSV export

**In the dashboard** (Downloads page → "Collection and buy list"): "⬇️ Full
collection (.csv)" or "⬇️ Owned, not in a deck (.csv)", downloaded straight
from the browser (`moxfield_collection_full.csv` /
`moxfield_collection_not_in_deck.csv`). The CSV is only built when you click.

**From the command line**, same output:

```bash
python export_moxfield_collection.py                     # full collection -> stdout
python export_moxfield_collection.py --not-in-deck        # owned, not run in any deck
python export_moxfield_collection.py -o collection.csv
```

One row per printing + foil status you own — quantities and purchase
prices are summed across the collection rows sharing that exact printing
(one row exists per printing, finish and Location, so a card kept in
several places has several rows, but Moxfield's own CSV format expects
one row per printing/foil).
Untracked bulk lots (no counted quantity — e.g. a pile of unsorted
basics) are excluded, same as everywhere else "tracked" totals are shown
in this app. Column mapping: `count`/`tradelist count` (0 if that exact
printing is run in any deck)/`name`/`edition` (lowercased set
code)/`condition` (always "Near Mint")/`language` (always
"English")/`foil`/`tags` (always blank)/`last modified` (current
timestamp — there's no per-lot last-modified data to draw from)/
`collector number`/`alter` (always FALSE)/`Proxy` (always FALSE, since
there's no Proxy tracking convention in this dashboard yet — see "Known
open items" in `PROJECT_STATE.md`)/`purchase price` (summed cost paid,
blank if never recorded).

## Win/loss stats

Computed dynamically, never stored — always reflects the live game log:

```sql
SELECT * FROM deck_stats WHERE games_played > 0 ORDER BY win_rate DESC;
```

By player (only counts games logged since `player_name` existed, i.e.
Phase 2 onward):

```sql
SELECT * FROM player_stats ORDER BY win_rate DESC;
```

Two more player-scoped metrics were added in Prompt Pass 7, both computed
in Python rather than plain SQL (an ELO-style rating needs to process
games in order, one at a time, which a single aggregate query can't
express) — `dashboard_lib/queries.py`'s `player_elo_ratings(conn)` and
`player_head_to_head_matrix(conn)`. The ELO variant scores a game's
winner a win against every other seated player and every pair of
non-winners a draw against each other (a straight 1v1 ELO's 50/50
baseline doesn't fit a 4-player pod), with all pairwise deltas for one
game computed from a ratings snapshot taken at that game's start and
applied together, so results don't depend on the arbitrary order players
happen to be listed in. The head-to-head matrix is a simpler literal
win-rate crosstab between every pair of players who've shared a game.

All four views/functions back the **Commander Game Tracking** page's
"Player & deck stats" tab, which also lets you log, edit, or delete
games — existing tracked decks via dropdown, or a known/free-text
opponent deck and player name with autofill from past entries — and
browse an actual rendered game history rather than a raw table, on its
"Log & manage games" tab.

## Local image cache

`cards.image_uri` stores the remote Scryfall URL, but the dashboard
shouldn't have to re-fetch every image over the network on every load.
`sync_images.py` downloads each referenced printing's image once to
`static/image_cache/<scryfall_id>.jpg` (one file per exact printing,
matching your owned art) and records the path, relative to `static/`, in
`cards.local_image_path`.

The cache sits under `static/` so Streamlit can serve it
(`server.enableStaticServing` in `.streamlit/config.toml`). Card grids and
deck tiles link each image as an `app/static/...` URL, so the browser
downloads it once and caches it. Before UI plan Phase 4, every rerun put
every visible image into the page as base64, about 6 MB for a 48-card grid.
If you have an older cache at the project root (`image_cache/`), launching
through `run.py` moves it automatically. If you start Streamlit directly,
run `python scripts/move_image_cache.py` once.

```bash
python sync_images.py              # download missing + prune orphaned
python sync_images.py --no-prune   # download only
python sync_images.py --prune-only # prune only, skip downloading
python sync_images.py --force      # re-download everything, even if cached
```

**Pruning** removes cached files for any printing no longer referenced
by your collection, any decklist, or any open shortlist row — e.g. after you cut
a card from a deck and it isn't sitting anywhere else. It clears
`local_image_path` back to NULL for those rows too (not the whole
`cards` row — card metadata is cheap to keep; images are the heavy part),
so if that printing gets referenced again later, it just re-downloads
cleanly rather than pointing at a dangling path.

Run it via the launcher (option 4) any time after adding
new cards, or periodically to clear out anything orphaned by deck edits.
I validated the full download → link → prune → re-link cycle against the
mock database (including deliberately orphaning 5 cached images and
confirming both the files and their DB paths were cleaned up correctly)
— the one thing I couldn't test here is a real Scryfall image download,
since this sandbox has no network access.

## The Binder — flagging stored cards that belong in it

The **Binder** (Edit → Binder, `pages/12_Binder.py`) is a storage Location,
720 slots by default, and this page lists the cards sitting in other storage
(`Box`, `Lands`, no Location) that should go in it. Rules, in
`dashboard_lib/binder.py`; a card is listed if it passes **any** one:

- **Value** — the copy is worth at least the minimum (default $1.50). A foil copy
  is judged on its foil price, a non-foil on the non-foil price.
- **Reserved List** and **Game changer** — whatever the price; each can be
  switched off.

Not listed: cards in a deck (unless you tick **Decks** in the filter row, off by default; Select all never ticks those, and moving one offers to drop it from the deck list), cards already in the Binder, basic lands, and
cards you dismissed with **Not for binder** (by card, every printing; Show
dismissed has an Undo). Locations you untick in the settings aren't scanned.
There's no scoring and no price history: a card that "went up" simply meets
the minimum at the last Card Data refresh, so the page shows the price date
and warns when it's over two weeks old.

**Take out of the binder** (lower on the same page) is the reverse: binder
cards worth less than the take-out value (default $1) that pass no rule, so
Reserved List and game changer cards stay. Unpriced cards and basic lands are
never listed. Ticked rows move to `Lands` (lands) or `Box`.

Rows start unticked; tick what you want (**Select all** skips lots a deck has
planned) and **Move selected to Binder**. Moves go through `writes.move_lot`,
so they show in Card Lookup's History ("moved to the binder"). The Binder is
ordinary storage to deck building. Nudges: Home counts qualifying cards, the
Collection Editor's Add form says when the card you just added qualifies (it
is still saved where you chose), and the Card Data refresh reports how many
cards newly qualify. Settings live in the `app_settings` table; dismissals in
`binder_dismissed`. Plan and as-built notes: `docs/archive/BINDER_PLAN.md`.

## Editable data

Deck names/metadata, mainboard, maybeboard, themes, collection lots, card
tags, and (Prompt Pass 12) mana tags are all
editable directly in the dashboard (Deck Editor and Card Database pages —
there's no separate Tag Editor page anymore; it was folded into Deck
Editor's Card Tags tab). (EDHREC salt scores used to be hand-editable here
too; that feature was retired dashboard-wide — see "EDHREC Salt Score"
below.)

## Next steps (not built yet)

- Proxy flag on the Turn 0 panel — still an open item, see below (needs
  the Location/Proxy convention confirmed first)
- Rule 0 tags — no data source yet (open item, see below)
- A discovery view of the *full* official Game Changers list (owned vs.
  not-yet-owned) — the Card Database's Game Changers tab only shows cards
  already in your database (owned, or run in a deck), not the whole
  official list
- An in-tool editor for mana tags (currently CSV-only, unlike Game
  Changer categories which got one in this update)
- EDHREC comparison — on the backburner per your call. The narrower
  hand-entered salt-score field that used to live in the Editor (now Card
  Database) as a stand-in for this was itself retired — see "EDHREC Salt
  Score" below —
  so there's currently no EDHREC-sourced data anywhere in the dashboard.
  (Commander Spellbook combo data, added since, is a *different* external
  source — see below. It isn't EDHREC and doesn't carry salt scores.)

## Commander Spellbook combos

The Decks page's **Combos** panel and the Card Database's "Check all
decks" button pull real combo data from
[Commander Spellbook](https://commanderspellbook.com)'s public
`find-my-combos` API — the one external combo database with a genuinely
lightweight integration path (no API key, no auth, no bulk download, one
small POST per deck, ~0.6–1.6s for a 100-card deck).

Two things get cached per deck, in `deck_combos`:

- **In this deck** — combos where every card is in the mainboard *right
  now*, including ones you assembled without meaning to. Each one expands
  to its cards, what it produces, the mana needed, its prerequisites,
  Spellbook's step-by-step writeup, and a link to the full page.
- **One card away** — combos exactly one card short. The main view here
  groups by the *missing* card and ranks by how many combos each one
  would complete, so it reads as a shopping list ("adding Phyrexian Altar
  completes 2 combos") rather than a wall of near-misses. Because this
  dashboard already tracks your collection, each missing card is flagged
  ✅ own it (free) / 🔶 own it (sleeved in another deck) / — don't own.

**This replaced the old hand-typed `decks.combos` field outright.** The
Deck Editor's "Combos" text area and its Turn 0 grid display are gone —
real combo detection instead of a manually-maintained guess at what
combos existed. `decks.combos` itself is left in the schema untouched
(same non-destructive treatment as `cards.edhrec_salt`), so any value
entered before this change isn't lost, there's just no editor or display
for it left in the dashboard.

A "🔄 Check Spellbook" result names the actual combos it found right in
its success message (`spellbook.combo_check_summary()`), e.g. *"4 combo(s)
in the deck: Psychosis Crawler + Peer into the Abyss → Near-infinite
lifeloss; … · 47 one card away"* — not just a bare count. That message is
stashed in `st.session_state` across the rerun that refreshes the tabs
below, so it's actually seen rather than flashed and lost. The Card
Database's bulk "Check all decks" does the same per deck it found
anything in.

Notes and limits worth knowing:

- **Zero combos found is a real answer, not a gap.** Spellbook only knows
  combos someone has submitted, so an unusual deck can legitimately come
  back empty.
- **Cached, never fetched on page load**, so the dashboard stays usable
  offline. The panel shows when it last checked, and warns once the deck
  has been edited since then; stale rows are kept and labelled rather than
  silently deleted, since the last known-good answer beats a blank panel.
  `deck_combo_sync` exists so "never checked" and "checked, found nothing"
  can't be confused — on their own both are zero rows.
- **Combos can require a generic template** (e.g. 'Permanent with "You
  don't lose the game due to having 0 or less life"') rather than a named
  card. Those are shown as "Also needs" instead of being silently dropped,
  so a combo listed as assembled may still hinge on one.
- Each combo also carries Spellbook's own **bracket tag** (Core, Powerful,
  Spicy, Oddball, Ruthless, Exhibition, Banned). It's shown as-is and
  deliberately *not* mapped onto this project's own 0–5 `decks.bracket`
  score — they're Spellbook's editorial categories for a combo, not WotC
  bracket numbers for a deck, and inventing an equivalence would be making
  up data. Still useful: a "Ruthless" combo in a deck you've marked
  bracket 2 is worth a look before Rule 0.
- Spellbook's per-combo `salt` field exists on the API but came back empty
  for all 416 variants across every deck here, so it's ignored. Salt
  tracking generally is still out of scope — see below.

Implementation: `dashboard_lib/spellbook.py` (API client and pure
normalizing helpers, no Streamlit, `requests` imported lazily so a machine
without it can still load the page), `deck_combos` / `deck_combo_sync` in
`schema.sql`, and `scripts/_test_spellbook_offline.py` for the offline
test harness (canned copies of real API responses).

## EDHREC Salt Score (retired)

A prior pass added a hand-maintained `cards.edhrec_salt` field, since
EDHREC salt scores aren't exposed by the Scryfall API. This was later
audited for a proper data source: EDHREC has no lightweight public API
for salt scores, and while MTGJSON does carry an `edhrecSaltiness` field,
it only ships inside MTGJSON's full-size exports (`AllPrintings` /
`AllIdentifiers` / `AtomicCards`, each hundreds of MB or more) — too
heavy an ongoing dependency to sync just for one hand-sized number in a
personal-scale, mostly-offline tool. The whole feature was removed as a
result: the Editor's (now Card Database's) Salt Scores sub-editor, the Decks page's Top 10
Saltiest panel, and every supporting query/write/loader function are
gone. `cards.edhrec_salt` itself is still physically declared in
`schema.sql`, per this project's rule of never dropping a column from a
live database, so any values entered before this change aren't lost —
there's just no read or write path to them left in the dashboard.
