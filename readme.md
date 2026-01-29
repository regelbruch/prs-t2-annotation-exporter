# Sony PRS-T2 Annotation Exporter

A small utility to export highlights and notes from a Sony PRS-T2 e-reader
(`books.db`) into two offline HTML files:

- `books.html` – index of all books with annotations
- `notes.html` – dynamic detail view (same filename, content changes per book)

This tool exists because the original Sony / third-party tools no longer work
on modern systems.

---

## Important note

**I am not a programmer.**

This script is provided as-is, without any guarantee, support, or ongoing
maintenance.

- No bug reports
- No feature requests
- No promise that it will keep working in the future

If it works for you: great.  
If not: feel free to adapt it for your own needs.

**Use at your own risk.**

---

## Requirements

- Windows
- Python 3.x
- Sony PRS-T2 (tested only with this model)

---

## Usage

1. Connect the PRS-T2 via USB
2. Check the database path in the script and change it according to your setup if necessary.
   (default: `E:\Sony_Reader\database\books.db`)
3. Run:
   - `python export_prst2_split_dynamic.py`
   - or double-click `export.bat`

Output will be written to the `output/` directory.

---

## Privacy

Your annotations and notes may contain personal data.

- The script runs locally
- No data is uploaded anywhere
- Do **not** commit your `books.db` or generated HTML files to GitHub

---

## License

MIT License. See `LICENSE`.
