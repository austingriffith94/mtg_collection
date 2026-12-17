"""
Bulk deck exports behind the Downloads page (pages/13_Downloads.py).

Per deck, up to five files:
  - mainboard CSV  (Count, Name, Edition, Collector Number)
  - shortlist CSV  (same columns + Status, Replaces, Notes)
  - Moxfield paste-format .txt (moxfield_export.export_deck_text)
  - printable deck sheet and pull sheet (.html), built by the caller
    (deck_sheet.py) and passed in as text

`build_zip()` packs whichever files were chosen for every selected deck into
one in-memory zip, one folder per deck, so a single click downloads the lot.

No Streamlit or pandas dependency (plain sqlite3 + stdlib csv/zipfile), like
moxfield_export.py, so everything here is unit-testable directly. The HTML
sheet is the only piece that needs Streamlit (it loads cached panels and
embeds art), so it is built by the page via a callback, never imported here.

The mainboard CSV uses the exact printing stored in deck_cards, the same as
the Moxfield text export. The shortlist is the deck's open deck_changes rows
(status 'idea' or 'planned'); a row not yet linked to a printing has no
set/number to write, so its Edition/Collector Number cells are blank rather
than the row being dropped (the text export skips them; a spreadsheet is a
better place to still see them).
"""
import csv
import io
import zipfile

from dashboard_lib import formatting as fmt, moxfield_export

MAINBOARD_HEADERS = ["Count", "Name", "Edition", "Collector Number"]
SHORTLIST_HEADERS = MAINBOARD_HEADERS + ["Status", "Replaces", "Notes"]


def _write_csv(headers, rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=headers)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def mainboard_csv_text(conn, deck_id):
    """Header + one row per mainboard printing, sorted by name. Plain
    positional access so it works with or without a row_factory."""
    raw = conn.execute(
        """SELECT dc.quantity, c.name, c.set_code, c.collector_number
           FROM deck_cards dc JOIN cards c ON c.scryfall_id = dc.scryfall_id
           WHERE dc.deck_id = ?
           ORDER BY c.name COLLATE NOCASE""",
        (deck_id,),
    ).fetchall()
    return _write_csv(MAINBOARD_HEADERS, [
        {"Count": qty or 1, "Name": name, "Edition": (set_code or "").lower(),
         "Collector Number": number}
        for qty, name, set_code, number in raw
    ])


def shortlist_csv_text(conn, deck_id):
    """Header + one row per open shortlist entry (ideas and staged swaps).
    Pure removals (no card to add) are left out: they are cuts, not
    candidates, and the Replaces column already records what an add displaces."""
    raw = conn.execute(
        """SELECT dch.quantity, COALESCE(c.name, dch.add_name), c.set_code,
                  c.collector_number, dch.status,
                  COALESCE(rc.name, dch.remove_name), dch.notes
           FROM deck_changes dch
           LEFT JOIN cards c  ON c.scryfall_id  = dch.add_scryfall_id
           LEFT JOIN cards rc ON rc.scryfall_id = dch.remove_scryfall_id
           WHERE dch.deck_id = ? AND dch.status IN ('idea', 'planned')
             AND (dch.add_scryfall_id IS NOT NULL OR dch.add_name IS NOT NULL)
           ORDER BY COALESCE(c.name, dch.add_name) COLLATE NOCASE""",
        (deck_id,),
    ).fetchall()
    return _write_csv(SHORTLIST_HEADERS, [
        {"Count": qty or 1, "Name": name, "Edition": (set_code or "").lower(),
         "Collector Number": number or "", "Status": status,
         "Replaces": replaces or "", "Notes": notes or ""}
        for qty, name, set_code, number, status, replaces, notes in raw
    ])


def deck_files(conn, deck_id, deck_name, want_mainboard=True, want_shortlist=True,
               moxfield=None, sheet_html=None, pull_html=None):
    """{filename: text} for one deck. `sheet_html` / `pull_html` are the
    already-built HTML sheets (None leaves them out). `moxfield` is None to
    skip the Moxfield paste-format .txt, False for the mainboard only, True to
    add the shortlist as a '// Maybeboard' section. A deck with no mainboard
    cards gets no .txt (it would be an empty file). Names carry the deck name
    so a file is still identifiable after it is dragged out of its folder."""
    base = fmt.safe_filename(deck_name)
    files = {}
    if want_mainboard:
        files[f"{base} - mainboard.csv"] = mainboard_csv_text(conn, deck_id)
    if want_shortlist:
        files[f"{base} - shortlist.csv"] = shortlist_csv_text(conn, deck_id)
    if moxfield is not None:
        text = moxfield_export.export_deck_text(conn, deck_id, include_maybeboard=moxfield)
        if text:
            suffix = " (with maybeboard)" if moxfield else ""
            files[f"{base} - moxfield{suffix}.txt"] = text + "\n"
    if sheet_html is not None:
        files[f"{base} - deck sheet.html"] = sheet_html
    if pull_html is not None:
        files[f"{base} - pull sheet.html"] = pull_html
    return files


def build_zip(per_deck_files):
    """Zip bytes from {deck folder name: {filename: text}}. Folder names are
    sanitised, and a duplicate deck name gets a numeric suffix rather than
    silently overwriting the other deck's files."""
    buf = io.BytesIO()
    used = set()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for deck_name, files in per_deck_files.items():
            folder = fmt.safe_filename(deck_name)
            unique, n = folder, 2
            while unique.casefold() in used:
                unique, n = f"{folder} ({n})", n + 1
            used.add(unique.casefold())
            for filename, text in files.items():
                zf.writestr(f"{unique}/{filename}", text.encode("utf-8"))
    return buf.getvalue()
