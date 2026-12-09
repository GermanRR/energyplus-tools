# Step 3 - Copy only the glazing layers you need from the library into a small IDF
#
# The full library has thousands of objects: loading it whole into a model makes
# EnergyPlus spend about 30 s just reading the input. Pick the layers here and
# paste the small file into your model instead. Names are those of the
# "EnergyPlus name" column of IGDB_glazing_layers_index.xlsx / .csv
# (case-insensitive).
#
# Run it as a whole (Run Python File) or cell by cell (# %% -> "Run Cell").
#
# Part of energyplus-tools (https://github.com/GermanRR/energyplus-tools), Apache-2.0.
# The selected layers are IGDB data (CC BY-ND 4.0): keep them for your own use.

# %% 1. Settings -------------------------------------------------------------
from pathlib import Path

LIBRARY = Path(r"C:\temp\window_export\IGDB_glazing_layers.idf")   # <- library built in step 2
OUT = LIBRARY.with_name("selected_glazing_layers.idf")
NAMES = [
    "CLEAR_6.DAT",
    "SB72 Starphire_10.VTA",
    "SB72 Starphire_10.VTA Rev",
]

# %% 2. Extract --------------------------------------------------------------
import re

text = LIBRARY.read_text(encoding="ascii")
by_name = {}
for block in text.split("\n\n"):
    if not re.search(r"^WindowMaterial:Glazing,\s*$", block, re.M):
        continue
    name = re.search(r"^\s*(.+?),\s+!- Name\s*$", block, re.M).group(1).strip()
    by_name[name.upper()] = block

found = [by_name[n.upper()] for n in NAMES if n.upper() in by_name]
missing = [n for n in NAMES if n.upper() not in by_name]
header = (f"! Glazing layers selected from {LIBRARY.name}\n"
          "! Data: International Glazing Database (IGDB), LBNL - CC BY-ND 4.0, for your own use.\n\n")
OUT.write_text(header + "\n\n".join(found) + "\n", encoding="ascii")
print(f"{len(found)} layers written to {OUT}")
if missing:
    print("Not found in the library:", missing)
