# advisor/

Grounded MTG deck analysis and chat with a swappable model. Design and
phasing live in [ADVISOR_PLAN.md](../../docs/archive/ADVISOR_PLAN.md); this file
describes what is built.

**Status: Phase 5** — analysis mode (four skills) and tool-based chat, on
Gemini or Anthropic (Claude Sonnet/Opus), switchable from the page sidebar.
No Ollama adapter (skipped, see docs/archive/ADVISOR_PLAN.md). Tag
suggestions (`tagging.py`) are used by the Deck Editor's Card Tags tab, not the
Advisor page ([TAG_SUGGESTIONS_PLAN.md](../../docs/archive/TAG_SUGGESTIONS_PLAN.md)).

**Read-only: nothing in this package writes to the database.** It returns
proposals; the page (`dashboard_lib/tag_panel.py`) calls `writes.*` only after
you tick rows and press Apply.

## How it works

Two layers keep guardrails identical for every model:

1. **Grounding (code).** `context.py` computes facts from the DB; `guard.py`
   validates every model answer before the user sees it.
2. **Provider (swappable).** `providers.py` hides the model behind
   `chat(messages, system, schema, tools) -> ProviderResponse`.

**Analysis mode** (`analysis.run_analysis`): build `DeckContext` → prompt
(skill text + computed facts + deck + candidates) → provider call with an
enum-constrained schema → `guard.check_analysis` → if violations, **one**
retry that lists them → return the result, with anything still failing
marked unverified (the page collapses these under a badge; nothing is hidden
or dropped).

**Chat mode** (`chat.run_chat_turn`): loop the provider against
`tools.TOOL_SPECS` (get_card, search_cards, list_decks, get_deck) until it
stops calling tools or hits the iteration/token budget, then one more
schema-only call asks it to restate its answer with every card it mentioned
— `guard.check_chat_answer` checks each one (name, quote, claimed roles)
against the *whole* database, since chat has no small pre-filtered pool to
enum names against the way analysis mode does. If that restate call fails,
the answer is still shown, just without a mention check. The restate step
isn't fully trusted either — a live check showed the model can quote a
card's text in its answer and still omit it from the restated list — so
every card actually resolved via a successful `get_card` call that turn is
folded into the checked mentions regardless of what the model self-reports.
Gated off per provider: the page only offers the Chat tab when
`provider.capabilities.tools` is true.

## Files

| File | Role |
|---|---|
| `context.py` | `build_deck_context`: deck cards, stats (curve, pips, role tallies), the user's deck notes, cached combos, candidate pool. `mechanical_roles` = oracle-text heuristics for ramp/draw/removal/wipe/tutor/counter. `deck_profile`: words that mark a deck out from its pool, for ranking candidates. `lookup_card_text`: front-face name resolution shared by `tools.get_card` and `guard.check_chat_answer`. |
| `schemas.py` | `analysis_schema(ctx)`: enum-constrained to one deck's pool. `chat_answer_schema()`: no enum, for the chat restate step. Both written in Gemini's response-schema dialect (uppercase types); `providers._gemini_schema_to_json_schema` translates for Claude. |
| `guard.py` | `check_analysis`: name (front-face match)/quote (oracle-text substring)/role checks for analysis mode, plus swap warnings (combo broken, Game Changer limit, combo added to a low bracket), `retry_prompt` for the corrective follow-up. `check_chat_answer`: the same name/quote/role checks for chat mentions, against the whole database instead of one deck's pool. |
| `tools.py` | Chat-mode tools (`get_card`, `search_cards`, `list_decks`, `get_deck`) and `dispatch`, which never raises — a bad call becomes an `{"error": ...}` result the model sees. `TOOL_SPECS` is the Gemini-dialect function-declaration list. |
| `providers.py` | `GeminiProvider` (REST, `x-goog-api-key` header, backoff on 429/5xx, function calling). `AnthropicProvider` (Phase 5; Messages API, forces a "respond" tool for schema output since Claude has no native schema param, caches the system prompt and tool definitions). `FakeProvider` for tests. |
| `analysis.py` | Analysis mode: prompt building and the validate/retry loop. |
| `chat.py` | Chat mode: the tool-call loop, its iteration/token budget, and the restate-then-check step. |
| `tagging.py` | Tag proposals: `run_tag_proposals` for one deck and layer (batches of 50 cards, one retry for problem cards), `classify` (new / same / conflict / none), `focus_report` (thin and broad labels), `starts_ticked`, `estimate_tokens`. Also `draft_definitions` (one line per undefined label) and `propose_vocabulary` (pass one for a layer with no defined labels). Returns proposals only. |
| `skills/tag_suggester.md` | System prompt for tag proposals. Not in `analysis.SKILLS`, since it has its own schema and guard. |
| `skills/tag_definitions.md` | System prompt for drafting a definition for each undefined label from sample cards. |
| `skills/tag_vocabulary.md` | System prompt for proposing up to 10 labels for a layer with none defined (Phase 6 pass one). |
| `skills/deck_doctor.md` | System prompt: general health check, up to 5 cuts and 5 adds. |
| `skills/upgrade_finder.md` | System prompt: assumes the deck's plan is fine, looks only for single-for-single power upgrades. |
| `skills/build_from_collection.md` | System prompt: maximise the deck using only owned cards, weighted toward thin computed roles and available (not sleeved) candidates. |
| `skills/cut_advisor.md` | System prompt: cuts-first, reads `games_played`/`win_rate` from COMPUTED FACTS (falls back to curve/roles below 5 games), adds are optional. |
| `skills/chat.md` | System prompt for chat mode (tool-first, no card facts from memory, read-only). |

All four analysis skills share `analysis.run_analysis`, `schemas.analysis_schema`
and `guard.check_analysis` — a skill is just a system prompt registered in
`analysis.SKILLS`; add a new one there without touching the grounding code.

Tag suggestions have their own schemas (`tag_schema`, `vocabulary_schema`) and
guards (`check_tags`, `check_vocabulary`). A tag row's evidence quote must be a
substring of the card's type line or oracle text; a failed quote marks the row
unverified, never drops it. Tag rows are capped at 2 per card, and Removal and
Interaction exclude each other (`EXCLUSIVE_LABELS`). Tests: `test_tagging.py`,
`test_tag_panel.py`.

Page: `pages/10_Advisor.py` (model toggle in the sidebar, Analysis and Chat
tabs). Tests: `tests/test_advisor.py` (offline, includes the starter eval
cases).

## Configuration

`.streamlit/secrets.toml` (gitignored):

```toml
[advisor]
google_api_key = "..."
gemini_model = "gemini-3.5-flash"      # optional; this is the default
anthropic_api_key = "..."              # optional; enables the Claude toggle
anthropic_model = "claude-sonnet-5-5"  # optional; this is the default
```

`GOOGLE_API_KEY` / `ANTHROPIC_API_KEY` in the environment also work.
`gemini-2.5-flash` is retired for this key; see the Phase 0 notes in the
plan. The sidebar toggle offers Gemini, Claude Sonnet 5.5 and Claude Opus
5.5 (`providers.ANTHROPIC_MODELS`); re-verify model IDs and pricing before
relying on cost comparisons, since both change.

## Things to know

- **Candidate pool** = owned, commander-legal, colour-identity-legal cards not
  already in the deck, free copies first, capped at 60 (the cap keeps the enum
  and prompt small). Candidates sleeved in another deck are flagged, not hidden.
  The 60 are chosen by `_select_candidates`: up to 10 cards one piece short of a
  combo (none in brackets 1–3, which bar two-card combos), then turns between best deck fit and the role
  order. Fit is `deck_profile`, a word-frequency comparison in plain Python: a
  relevance hint with no card knowledge, so it can miss a card or promote one
  that only shares wording.
- **Violations vs warnings.** A violation means a fact in the answer is wrong:
  it unverifies the item and triggers the retry. A warning is a true fact about
  what the swap does (breaks a combo, passes the Game Changer or fast-mana
  limit); the
  suggestion can still be right, so it does neither.
- **Bracket limits are advisory.** `decks.bracket` is the user's own score, and
  `BRACKET_RULES` in `dashboard_lib/brackets.py` follows Wizards' Dec 14, 2026
  bracket update (Game Changer and fast-mana limits, whether two-card combos
  are allowed). Change it there if the rules or your table differ. Which cards
  are Game Changers, and which are fast mana, comes from Scryfall
  (`cards.is_game_changer` / `game_changer_category`), refreshed with Card Data.
  Not modelled: mass land denial and the one-extra-turn limit.
- **Past rejections are deliberately not fed back.** Dropped Shortlist ideas stay
  out of the prompt so the advice doesn't just reinforce old decisions; a card
  rejected once can become right later.
- **Deck notes are the user's intent, not verified facts,** and the prompt labels
  them that way. Chat mode doesn't see them yet; only analysis mode does.
- **Roles are heuristics.** A disagreement means "the card's text does not
  match the claimed role by our regexes", which can occasionally be our miss.
  Tune the regexes in `context.py`, not the guard.
- **Chat budgets.** `chat.MAX_TOOL_ITERATIONS` (6) caps tool-call rounds per
  turn; `chat.TOKEN_CEILING` (30k) caps total tokens per turn. Hitting either
  ends the turn with an error rather than a silent partial answer.
- **Chat history is answers only.** The page only persists `{"role",
  "content"}` turns across messages; a turn's tool calls and the restate
  round-trip live only inside that one `run_chat_turn` call. The model can
  always look a card up again next turn, so nothing is lost by this.
- **Verified means the facts are real**, not that the advice is good.
- **Commander** cannot be cut or replaced; guard treats it as unknown for cuts.
- NULLs from pandas must go through `context._records` (NaN is truthy).
