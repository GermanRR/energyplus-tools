# Optional step - Inspect the structure of a Berkeley Lab WINDOW database (w8.mdb)
#
# Diagnostic only: the library is built with export_window_glass.py and
# build_glazing_library.py. Use this script if the export fails, for example
# with a different WINDOW version, to see which tables and columns exist.
#
# Read-only. For every user table: columns, types, size and two sample rows
# (long values truncated, binary values only show their length). The report is
# written to window_db_schema.txt, next to the copy of the database.
#
# Run it as a whole (Run Python File) or cell by cell (# %% -> "Run Cell").
# Work on a COPY of the database, never on the file WINDOW is using.
#
#   pip install pyodbc access-parser
#
# Part of energyplus-tools (https://github.com/GermanRR/energyplus-tools), Apache-2.0.

# %% 1. Settings -------------------------------------------------------------
from pathlib import Path

DB_PATH = Path(r"C:\temp\w8_copy.mdb")        # <- path to your COPY of w8.mdb
BACKEND = "pyodbc"                            # "pyodbc" (fast) or "access-parser" (pure Python, slow)
ROWS = 2                                      # sample rows per table
MAX_CHARS = 60                                # truncate long text values
OUT = DB_PATH.with_name("window_db_schema.txt")

# %% 2. Environment ----------------------------------------------------------
import datetime
import platform
import struct
import traceback

BITS = struct.calcsize("P") * 8
print(f"Python {platform.python_version()} {BITS}-bit on {platform.system()}")
print(f"Database: {DB_PATH}  exists={DB_PATH.is_file()}")
if DB_PATH.is_file():
    print(f"Size: {DB_PATH.stat().st_size / 1e6:,.1f} MB")

if BACKEND == "pyodbc":
    import pyodbc
    print("ODBC drivers visible to this Python:")
    for d in pyodbc.drivers():
        print("   ", d)


def fmt(value, n=MAX_CHARS):
    """Short, single-line representation of a cell value."""
    if value is None:
        return "NULL"
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"<binary {len(bytes(value))} bytes>"
    text = str(value).replace("\r", " ").replace("\n", " | ").replace("\t", " ")
    if text == "":
        return "''"
    return text if len(text) <= n else f"{text[:n]}... ({len(text)} chars)"


# %% 3. Read the structure ---------------------------------------------------
tables = []  # one dict per table: name, size, columns [(name, type)], samples [[...]], error

if BACKEND == "pyodbc":
    access_drivers = [d for d in pyodbc.drivers() if "access" in d.lower()]
    if not access_drivers:
        raise RuntimeError(
            f"No Microsoft Access ODBC driver for this {BITS}-bit Python. "
            "Install the 'Microsoft Access Database Engine' with the same bitness, "
            "or set BACKEND = 'access-parser'."
        )
    driver = access_drivers[0]
    backend_label = f"pyodbc ({driver})"
    conn = pyodbc.connect(f"DRIVER={{{driver}}};DBQ={DB_PATH};ReadOnly=1;", autocommit=True)
    names = sorted({t.table_name for t in conn.cursor().tables(tableType="TABLE")}, key=str.lower)
    print(f"{len(names)} tables found")

    for name in names:
        info = {"name": name, "size": "?", "columns": [], "samples": [], "error": None}
        try:
            try:  # the driver's column catalogue fails on some tables (UnicodeDecodeError)
                types = {c.column_name: f"{c.type_name}({c.column_size})"
                         for c in conn.cursor().columns(table=name)}
            except Exception:
                types = {}
            n = conn.cursor().execute(f"SELECT COUNT(*) FROM [{name}]").fetchone()[0]
            info["size"] = f"{n:,} rows"
            cur = conn.cursor().execute(f"SELECT TOP {ROWS} * FROM [{name}]")
            info["columns"] = [(d[0], types.get(d[0]) or d[1].__name__) for d in cur.description]
            info["samples"] = [list(r) for r in cur.fetchall()]
        except Exception:
            info["error"] = traceback.format_exc()
            print(f"ERROR in table {name}:\n{info['error']}")
        tables.append(info)
    conn.close()

elif BACKEND == "access-parser":
    import logging
    from access_parser import AccessParser

    backend_label = "access-parser (pure Python)"
    logging.getLogger("access_parser").setLevel(logging.ERROR)
    print("Loading the whole file in memory, this can take a minute or two...")
    db = AccessParser(str(DB_PATH))
    names = sorted((n for n in db.catalog if not n.startswith("MSys")), key=str.lower)
    print(f"{len(names)} tables found")

    TYPE_NAMES = {1: "BOOLEAN", 2: "BYTE", 3: "INTEGER", 4: "LONG", 5: "CURRENCY",
                  6: "SINGLE", 7: "DOUBLE", 8: "DATETIME", 9: "BINARY", 10: "TEXT",
                  11: "OLE", 12: "MEMO", 15: "GUID", 16: "NUMERIC", 18: "COMPLEX"}

    for name in names:
        info = {"name": name, "size": "?", "columns": [], "samples": [], "error": None}
        try:
            table = db.get_table(name)
            cols = [c for _, c in sorted(table.columns.items())]
            info["columns"] = [(c.col_name_str, TYPE_NAMES.get(c.type, f"type {c.type}")) for c in cols]
            pages = list(table.table.linked_pages)
            info["size"] = f"{len(pages):,} data pages"
            table.table.linked_pages = pages[:1]  # parse only the first page for the samples
            first = table.parse()
            table.table.linked_pages = pages
            for i in range(ROWS):
                row = [first[c][i] if isinstance(first.get(c), list) and i < len(first[c]) else None
                       for c, _ in info["columns"]]
                if any(v is not None for v in row):
                    info["samples"].append(row)
        except Exception:
            info["error"] = traceback.format_exc()
            print(f"ERROR in table {name}:\n{info['error']}")
        tables.append(info)

else:
    raise ValueError("BACKEND must be 'pyodbc' or 'access-parser'")

# %% 4. Write the report -----------------------------------------------------
lines = [
    f"Database : {DB_PATH.name}  ({DB_PATH.stat().st_size / 1e6:,.1f} MB)",
    f"Backend  : {backend_label}",
    f"Python   : {platform.python_version()} {BITS}-bit, {platform.system()}",
    f"Date     : {datetime.datetime.now():%Y-%m-%d %H:%M}",
    f"Tables   : {len(tables)}",
    "",
    "SUMMARY",
    f"{'Table':<40} {'Size':>20} {'Cols':>5}",
]
for t in tables:
    lines.append(f"{t['name']:<40} {t['size']:>20} {len(t['columns']):>5}"
                 + ("   ERROR" if t["error"] else ""))
summary_end = len(lines)

for t in tables:
    lines += ["", "=" * 100, f"TABLE {t['name']}  -  {t['size']}", "=" * 100]
    if t["error"]:
        lines.append("  ERROR:")
        lines += ["    " + e for e in t["error"].splitlines()]
    width = max((len(c) for c, _ in t["columns"]), default=10)
    for j, (col, typ) in enumerate(t["columns"]):
        samples = " | ".join(fmt(r[j]) for r in t["samples"])
        lines.append(f"  {col:<{width}}  {typ:<14} {samples}")

OUT.write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines[:summary_end]))
print(f"\nFull report written to: {OUT}")
