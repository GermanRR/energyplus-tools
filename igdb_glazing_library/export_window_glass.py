# Step 1 - Export the glass library of a Berkeley Lab WINDOW database (w8.mdb)
#
# Read-only. Writes, in OUT_DIR:
#   glass.csv               table Glass: integrated optical values of every glazing layer
#   glazing_properties.csv  table GlazingProperties: IGDB metadata (NFRC ID, type, coated side...)
#   glazing_types.csv       table GlazingTypes: names of the glazing type IDs
#   export_report.txt       database version, driver and number of rows exported
#
# Run it as a whole (Run Python File) or cell by cell (# %% -> "Run Cell").
# Work on a COPY of the database, never on the file WINDOW is using.
#
#   pip install pyodbc
#
# Part of energyplus-tools (https://github.com/GermanRR/energyplus-tools), Apache-2.0.
# The exported data come from the International Glazing Database (IGDB, LBNL),
# licensed CC BY-ND 4.0: keep them for your own use, do not redistribute them.

# %% 1. Settings -------------------------------------------------------------
from pathlib import Path

DB_PATH = Path(r"C:\temp\w8_copy.mdb")        # <- path to your COPY of w8.mdb
OUT_DIR = DB_PATH.parent / "window_export"    # output folder

TABLES = {                                    # table -> CSV file
    "Glass": "glass.csv",
    "GlazingProperties": "glazing_properties.csv",
    "GlazingTypes": "glazing_types.csv",
}

# %% 2. Connect --------------------------------------------------------------
import csv
import datetime
import platform
import struct

import pyodbc

bits = struct.calcsize("P") * 8
drivers = [d for d in pyodbc.drivers() if "access" in d.lower()]
if not drivers:
    raise RuntimeError(
        f"No Microsoft Access ODBC driver for this {bits}-bit Python. Install the "
        "'Microsoft Access Database Engine' with the same bitness as Python."
    )
OUT_DIR.mkdir(parents=True, exist_ok=True)
conn = pyodbc.connect(f"DRIVER={{{drivers[0]}}};DBQ={DB_PATH};ReadOnly=1;", autocommit=True)
db_version = conn.cursor().execute("SELECT TOP 1 [DBVersion] FROM [DBInfo]").fetchone()[0]
print(f"Connected to {DB_PATH} (WINDOW database version {db_version})")


def cell(value):
    """Value as written to the CSV files (binary data only by its length)."""
    if value is None:
        return ""
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"<binary {len(bytes(value))} bytes>"
    return value


def export(table, path):
    """Stream a whole table to a CSV file. Returns the number of rows."""
    cur = conn.cursor().execute(f"SELECT * FROM [{table}]")
    n = 0
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([d[0] for d in cur.description])
        while rows := cur.fetchmany(1000):
            w.writerows([cell(v) for v in r] for r in rows)
            n += len(rows)
    return n


# %% 3. Export the tables ----------------------------------------------------
report = [
    f"Database : {DB_PATH}",
    f"WINDOW database version (DBInfo.DBVersion): {db_version}",
    f"Driver   : {drivers[0]}",
    f"Python   : {platform.python_version()} {bits}-bit, {platform.system()}",
    f"Date     : {datetime.datetime.now():%Y-%m-%d %H:%M}",
    "",
]
for table, filename in TABLES.items():
    n = export(table, OUT_DIR / filename)
    report.append(f"{filename:<24} {n:>7,} rows  (table {table})")
    print(f"{filename:<24} {n:>7,} rows")

conn.close()
(OUT_DIR / "export_report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
print(f"\nDone. Files in: {OUT_DIR}")
