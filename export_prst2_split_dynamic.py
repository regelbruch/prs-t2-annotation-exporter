#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sqlite3
import datetime
import json
import html
from pathlib import Path

DB_PATH = r"E:\Sony_Reader\database\books.db"
OUT_DIR = Path("output")
BOOKS_FILE = "books.html"
NOTES_FILE = "notes.html"

TYPE_LABEL = {10: "Markierung", 11: "Notiz"}

def ms_to_dt_str(ms):
    if ms is None:
        return ""
    try:
        ms_int = int(ms)
        dt = datetime.datetime.fromtimestamp(ms_int / 1000.0)
        return dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(ms)

def load_rows(con):
    return con.execute("""
        SELECT
            b._id            AS book_id,
            b.title          AS title,
            b.author         AS author,
            a._id            AS ann_id,
            a.markup_type    AS markup_type,
            a.added_date     AS added_date,
            a.page           AS page,
            a.total_page     AS total_page,
            a.marked_text    AS marked_text,
            a.name           AS name
        FROM annotation a
        LEFT JOIN books b
          ON a.content_id = b._id
        ORDER BY
            COALESCE(b.title, ''), COALESCE(b.author, ''), a.added_date ASC, a._id ASC
    """).fetchall()

def group_data(rows):
    # Wir bauen eine JSON-Struktur:
    # books: [{id, title, author, count}]
    # ann: { book_id: [ {type,label,page,total_page,added,text,note}, ... ] }
    ann_map = {}
    books_map = {}

    for r in rows:
        book_id = r["book_id"]
        title = r["title"] or f"(Unbekanntes Buch #{book_id})"
        author = r["author"] or ""

        books_map[book_id] = {"id": book_id, "title": title, "author": author}

        mtype = r["markup_type"]
        try:
            mtype_int = int(mtype) if mtype is not None else -1
        except Exception:
            mtype_int = -1

        label = TYPE_LABEL.get(mtype_int, f"Typ {mtype}")

        marked_text = (r["marked_text"] or "").strip()
        name = (r["name"] or "").strip()

        show_text = marked_text
        show_note = ""

        # Heuristik wie bisher (dein DB-Sample passt dazu sehr gut):
        if mtype_int == 11:
            if name:
                show_note = name
        else:
            if name and not show_text:
                show_text = name

        ann = {
            "type": mtype_int,
            "label": label,
            "page": r["page"],
            "total_page": r["total_page"],
            "added": ms_to_dt_str(r["added_date"]),
            "text": show_text,
            "note": show_note,
        }
        ann_map.setdefault(str(book_id), []).append(ann)

    books = []
    for bid, b in books_map.items():
        count = len(ann_map.get(str(bid), []))
        books.append({**b, "count": count})

    # stabile Sortierung
    books.sort(key=lambda x: ((x["title"] or "").lower(), (x["author"] or "").lower()))

    # optional: Bücher ohne Annotationen rausfiltern (normalerweise alle drin)
    books = [b for b in books if b["count"] > 0]

    return books, ann_map

def css_common():
    return """
    body { font-family: system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif; margin: 24px; line-height: 1.45; }
    h1 { margin: 0 0 16px 0; }
    .meta { opacity: .75; margin-bottom: 20px; }
    .toc { margin: 18px 0 28px 0; padding: 14px 16px; background: #f6f6f6; border-radius: 12px; }
    .toc ul { margin: 8px 0 0 18px; }
    .muted { opacity: .7; }
    a { color: inherit; }
    """

def css_notes():
    return """
    .toplink { margin: 0 0 14px 0; }
    .sub { opacity: .75; margin: 0 0 14px 0; }
    .ann { padding: 10px 0; border-bottom: 1px solid #efefef; }
    .ann:last-child { border-bottom: 0; }
    .annhead { font-size: 12px; opacity: .75; margin-bottom: 6px; }
    .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; background: #eee; margin-right: 8px; }
    .text { white-space: pre-wrap; }
    .note { margin-top: 8px; padding: 10px 12px; background: #f3f3ff; border-radius: 10px; } /* Notiz dezent farblich */
    .empty { padding: 14px 16px; background: #f6f6f6; border-radius: 12px; }
    """

def write_books_html(out_dir, books):
    items = []
    for b in books:
        label = f'{b["title"]}' + (f' — {b["author"]}' if b["author"] else "")
        # Link führt immer auf notes.html (gleichbleibender Name), Auswahl via Hash
        items.append(
            f'<li><a href="{NOTES_FILE}#book={html.escape(str(b["id"]))}">'
            f'{html.escape(label)}</a> <span class="muted">({b["count"]})</span></li>'
        )

    doc = f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PRS-T2 Annotationen – Bücher</title>
<style>{css_common()}</style>
</head>
<body>
<h1>PRS-T2 Annotationen</h1>
<div class="meta">{len(books)} Bücher mit Annotationen · Quelle: {html.escape(DB_PATH)}</div>

<div class="toc">
  <b>Bücher</b>
  <ul>
    {chr(10).join(items)}
  </ul>
</div>

<p class="muted">Beim Klick öffnet sich <b>notes.html</b> (immer derselbe Dateiname) und zeigt nur das gewählte Buch.</p>
</body>
</html>
"""
    (out_dir / BOOKS_FILE).write_text(doc, encoding="utf-8")

def write_notes_html(out_dir, books, ann_map):
    # Daten als JSON einbetten (einfach & offline-fest)
    payload = {"books": books, "ann": ann_map}
    payload_json = json.dumps(payload, ensure_ascii=False)

    # JS: liest Hash "#book=<id>" und rendert nur dieses Buch
    js = r"""
    const DATA = window.__DATA__;
    function getBookIdFromHash() {
      const h = (location.hash || "").replace(/^#/, "");
      const m = h.match(/(?:^|&)book=([^&]+)/);
      return m ? decodeURIComponent(m[1]) : "";
    }
    function esc(s) {
      return String(s ?? "")
        .replaceAll("&","&amp;")
        .replaceAll("<","&lt;")
        .replaceAll(">","&gt;")
        .replaceAll('"',"&quot;")
        .replaceAll("'","&#039;");
    }

    function render() {
      const bookId = getBookIdFromHash();
      const root = document.getElementById("root");

      if (!bookId) {
        root.innerHTML = `<div class="empty">
          <b>Kein Buch gewählt.</b><br>
          Bitte über <a href="books.html">books.html</a> ein Buch anklicken.
        </div>`;
        document.title = "PRS-T2 Annotationen – notes";
        return;
      }

      const book = (DATA.books || []).find(b => String(b.id) === String(bookId));
      const anns = (DATA.ann || {})[String(bookId)] || [];

      const title = book ? book.title : `(Unbekanntes Buch #${bookId})`;
      const author = book?.author || "";
      const subtitle = `${author ? esc(author) + " · " : ""}${anns.length} Annotation(en)`;

      document.getElementById("h1").textContent = title;
      document.getElementById("sub").innerHTML = subtitle;

      document.title = `PRS-T2 Annotationen – ${title}`;

      const blocks = anns.map(a => {
        const headBits = [];
        headBits.push(`<span class="badge">${esc(a.label)}</span>`);
        if (a.page != null && a.total_page != null) headBits.push(`Seite ${esc(a.page)}/${esc(a.total_page)}`);
        else if (a.page != null) headBits.push(`Seite ${esc(a.page)}`);
        if (a.added) headBits.push(esc(a.added));

        const textHtml = a.text ? `<div class="text">${esc(a.text)}</div>` : "";
        const noteHtml = a.note ? `<div class="note"><b>Notiz:</b> ${esc(a.note)}</div>` : "";

        return `<div class="ann">
          <div class="annhead">${headBits.join(" · ")}</div>
          ${textHtml}
          ${noteHtml}
        </div>`;
      }).join("\n");

      root.innerHTML = blocks || `<div class="empty">Keine Annotationen gefunden.</div>`;
    }

    window.addEventListener("hashchange", render);
    window.addEventListener("DOMContentLoaded", render);
    """

    doc = f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PRS-T2 Annotationen – notes</title>
<style>{css_common() + css_notes()}</style>
</head>
<body>
<p class="toplink"><a href="{BOOKS_FILE}">← zurück zur Bücherliste</a></p>
<h1 id="h1">notes</h1>
<div id="sub" class="sub"></div>

<div id="root"></div>

<script>
window.__DATA__ = {payload_json};
</script>
<script>
{js}
</script>
</body>
</html>
"""
    (out_dir / NOTES_FILE).write_text(doc, encoding="utf-8")

def main():
    db = Path(DB_PATH)
    if not db.exists():
        raise SystemExit(f"FEHLER: DB nicht gefunden: {db}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(str(db))
    con.row_factory = sqlite3.Row

    tables = {r["name"] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    if "annotation" not in tables or "books" not in tables:
        raise SystemExit("FEHLER: Erwartete Tabellen 'annotation' und/oder 'books' fehlen.")

    rows = load_rows(con)
    if not rows:
        raise SystemExit("Keine Annotationen gefunden.")

    books, ann_map = group_data(rows)

    write_books_html(OUT_DIR, books)
    write_notes_html(OUT_DIR, books, ann_map)

    print(f"OK: { (OUT_DIR / BOOKS_FILE).resolve() }")
    print(f"OK: { (OUT_DIR / NOTES_FILE).resolve() }")

if __name__ == "__main__":
    main()
