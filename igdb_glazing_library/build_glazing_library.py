# Step 2 - Build an EnergyPlus library of glazing layers from the WINDOW / IGDB export
#
# Input  (folder EXPORT_DIR, written by export_window_glass.py):
#   glass.csv               WINDOW glass library: integrated optical values per layer
#   glazing_properties.csv  IGDB metadata: NFRC ID, glazing type, coated side, ...
#   glazing_types.csv       names of the glazing type IDs (optional)
# Output (same folder):
#   IGDB_glazing_layers.idf         one WindowMaterial:Glazing (SpectralAverage) per layer
#   IGDB_glazing_layers_index.csv   one row per object, to search and filter
#   IGDB_glazing_layers_index.xlsx  the same, if openpyxl is installed
#
# The optical values are the spectral averages that WINDOW pre-calculated from the
# IGDB spectral data (they are identical to the Precalc_* columns of
# GlazingProperties; standard W5_NFRC_2003 in WINDOW 8). EnergyPlus uses them as they are.
#
# Orientation: EnergyPlus "front" is the face towards the outside. Each layer is
# written as stored in the IGDB (front = IGDB front side). For asymmetric layers
# (coatings, films...) a reversed copy named "<name> Rev" is added, with front
# and back properties swapped, to place the coating on the other face.
#
# Run it as a whole (Run Python File) or cell by cell (# %% -> "Run Cell").
#   pip install pandas openpyxl
#
# Part of energyplus-tools (https://github.com/GermanRR/energyplus-tools), Apache-2.0.
# The generated files contain data of the International Glazing Database (IGDB, LBNL),
# licensed CC BY-ND 4.0: keep them for your own use, do not redistribute them.

# %% 1. Settings -------------------------------------------------------------
from pathlib import Path

EXPORT_DIR = Path(r"C:\temp\window_export")   # <- folder written by export_window_glass.py
OUT_IDF = EXPORT_DIR / "IGDB_glazing_layers.idf"
OUT_INDEX = EXPORT_DIR / "IGDB_glazing_layers_index.csv"

ADD_REVERSED = True       # add "<name> Rev" for asymmetric layers
ASYM_TOL = 0.005          # asymmetric if front/back reflectance or emissivity differ by more than this
INCLUDE_TYPES = None      # None = all, or a set of labels of the "Type" column, e.g. {"Monolithic", "Laminate"}
EXCLUDE_FLAGGED = False   # True = leave out switchable states and composite / insulating layers

# Used only if glazing_types.csv is missing. 1 and 2 are the names stored in WINDOW 8;
# 3, 5, 6 and 10 are inferred from the records of each type.
GLAZING_TYPES = {1: "Unknown", 2: "Monolithic", 3: "Coated", 5: "Applied film",
                 6: "Laminate", 10: "Thermochromic"}
THERMOCHROMIC_TYPE_ID = 10                            # one record per temperature state
SWITCHABLE_MAKERS = ("SAGE Electrochromics", "View")  # electrochromic: one record per tint state

# %% 2. Load and merge -------------------------------------------------------
import datetime
import unicodedata

import pandas as pd

glass = pd.read_csv(EXPORT_DIR / "glass.csv", encoding="utf-8-sig")
props = pd.read_csv(EXPORT_DIR / "glazing_properties.csv", encoding="utf-8-sig")
types_csv = EXPORT_DIR / "glazing_types.csv"
if types_csv.is_file():  # exact labels from the GlazingTypes table
    t = pd.read_csv(types_csv, encoding="utf-8-sig")
    GLAZING_TYPES.update(dict(zip(t["ID"], t["Type"].astype(str).str.strip())))
else:
    print("glazing_types.csv not found: using the type names defined in the settings")

glass = glass[glass["ID"] != -1]                      # WINDOW's "default" record
df = glass.merge(props, how="left", left_on="Name", right_on="FileName", suffixes=("", "_gp"))
print(f"{len(df)} layers, {int(df['FileName'].isna().sum())} without IGDB metadata")

df["Type"] = df["GlazingTypeID"].map(GLAZING_TYPES).fillna("Unknown")
df["IGDB"] = df["Source"].astype(str).str.replace("IGDB ", "", regex=False)

# %% 3. Checks and flags -----------------------------------------------------
num = ["Thickness", "Tsol", "Rsol1", "Rsol2", "Tvis", "Rvis1", "Rvis2", "Tir", "emis1", "emis2", "Conductivity"]
problems = {
    "missing values": df[num].isna().any(axis=1),
    "thickness or conductivity <= 0": (df["Thickness"] <= 0) | (df["Conductivity"] <= 0),
    "value outside 0-1": ((df[num[1:-1]] < 0) | (df[num[1:-1]] > 1)).any(axis=1),
    "emissivity not in (0, 1)": (df[["emis1", "emis2"]] <= 0).any(axis=1) | (df[["emis1", "emis2"]] >= 1).any(axis=1),
    "T + R > 1": ((df["Tsol"] + df[["Rsol1", "Rsol2"]].max(axis=1)) > 1)
                 | ((df["Tvis"] + df[["Rvis1", "Rvis2"]].max(axis=1)) > 1),
    "Tir + emissivity > 1": (df["Tir"] + df[["emis1", "emis2"]].max(axis=1)) > 1,
    "front/back transmittance differ": ((df["Tsol"] - df["Tsol2"]).abs() > 1e-3)
                                       | ((df["Tvis"] - df["Tvis2"]).abs() > 1e-3),
}
bad = pd.Series(False, index=df.index)
for label, mask in problems.items():
    print(f"  check {label:<34} {int(mask.sum())}")
    bad |= mask
if bad.any():
    print(f"Skipping {int(bad.sum())} layers that fail the checks:", df.loc[bad, "Name"].tolist()[:20])
df = df[~bad].copy()

switchable = ((df["GlazingTypeID"] == THERMOCHROMIC_TYPE_ID)
              | df["Type"].str.contains("chrom", case=False)
              | df["Manufacturer"].str.startswith(SWITCHABLE_MAKERS, na=False))
composite = df["Conductivity"] < 0.15
df["Flags"] = ""
df.loc[switchable, "Flags"] += "switchable glazing state; "
df.loc[composite, "Flags"] += "composite or insulating layer (k < 0.15 W/m-K); "
df.loc[df["Tvis"] < 0.01, "Flags"] += "opaque (Tvis < 0.01); "
df["Flags"] = df["Flags"].str.rstrip("; ")
df["Special"] = switchable | composite

if INCLUDE_TYPES:
    df = df[df["Type"].isin(INCLUDE_TYPES)]
if EXCLUDE_FLAGGED:
    df = df[~df["Special"]]

df["Asymmetric"] = (pd.concat([(df["Rsol1"] - df["Rsol2"]).abs(), (df["Rvis1"] - df["Rvis2"]).abs(),
                               (df["emis1"] - df["emis2"]).abs()], axis=1).max(axis=1) > ASYM_TOL)
df = df.sort_values(["Type", "Manufacturer", "Name"], key=lambda s: s.astype(str).str.lower())
print(f"{len(df)} layers kept, {int(df['Asymmetric'].sum())} asymmetric")

# %% 4. Build the objects ----------------------------------------------------
def ascii_text(text):
    """Plain ASCII for IDF comments (EnergyPlus and IDF Editor are happiest with it)."""
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return ""
    text = str(text).replace("\u00ae", "(R)").replace("\u2122", "(TM)").replace("\u00a9", "(C)")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(text.replace("!", "").split())


def coated(side, reversed_):
    side = side if isinstance(side, str) else "Unknown"
    return {"Front": "Back", "Back": "Front"}.get(side, side) if reversed_ else side


def glazing_object(r, reversed_=False):
    f, b = ("1", "2") if not reversed_ else ("2", "1")
    name = r["Name"] + (" Rev" if reversed_ else "")
    v = {
        "Thickness {m}": f"{r['Thickness'] / 1000:.7g}",
        "Solar Transmittance at Normal Incidence": f"{r['Tsol']:.5f}",
        "Front Side Solar Reflectance at Normal Incidence": f"{r['Rsol' + f]:.5f}",
        "Back Side Solar Reflectance at Normal Incidence": f"{r['Rsol' + b]:.5f}",
        "Visible Transmittance at Normal Incidence": f"{r['Tvis']:.5f}",
        "Front Side Visible Reflectance at Normal Incidence": f"{r['Rvis' + f]:.5f}",
        "Back Side Visible Reflectance at Normal Incidence": f"{r['Rvis' + b]:.5f}",
        "Infrared Transmittance at Normal Incidence": f"{r['Tir']:.5f}",
        "Front Side Infrared Hemispherical Emissivity": f"{r['emis' + f]:.5f}",
        "Back Side Infrared Hemispherical Emissivity": f"{r['emis' + b]:.5f}",
        "Conductivity {W/m-K}": f"{r['Conductivity']:.4g}",
    }
    nfrc = "" if pd.isna(r["NFRC_ID"]) else f"NFRC {int(r['NFRC_ID'])} | "
    coating = r["Coating_Name"] if isinstance(r["Coating_Name"], str) else ""
    lines = [f"! {ascii_text(r['ProductName'])} | {ascii_text(r['Manufacturer'])}",
             f"! {nfrc}IGDB {r['IGDB']} | {r['Type']} | coated side: {coated(r['Coated_Side'], reversed_)}"
             + (f" | {ascii_text(coating)}" if coating not in ("", "N/A", "Unknown") else "")]
    if reversed_:
        lines.append(f"! Reversed copy of '{r['Name']}': front and back properties swapped")
    if r["Flags"]:
        lines.append(f"! WARNING: {r['Flags']}")
    fields = [("Name", name), ("Optical Data Type", "SpectralAverage"),
              ("Window Glass Spectral Data Set Name", "")] + list(v.items())
    lines.append("WindowMaterial:Glazing,")
    for i, (label, value) in enumerate(fields):
        end = ";" if i == len(fields) - 1 else ","
        lines.append(f"  {value + end:<26} !- {label}")
    index_row = {
        "EnergyPlus name": name, "Reversed": reversed_, "IGDB file": r["Name"],
        "Product": ascii_text(r["ProductName"]), "Manufacturer": ascii_text(r["Manufacturer"]),
        "Type": r["Type"], "Coated side (this object)": coated(r["Coated_Side"], reversed_),
        "NFRC ID": None if pd.isna(r["NFRC_ID"]) else int(r["NFRC_ID"]), "IGDB version": r["IGDB"],
        "Thickness mm": round(r["Thickness"], 3), "Tsol": round(r["Tsol"], 4),
        "Rsol front": round(r["Rsol" + f], 4), "Rsol back": round(r["Rsol" + b], 4),
        "Tvis": round(r["Tvis"], 4), "Rvis front": round(r["Rvis" + f], 4), "Rvis back": round(r["Rvis" + b], 4),
        "Emis front": round(r["emis" + f], 4), "Emis back": round(r["emis" + b], 4),
        "Conductivity W/m-K": round(r["Conductivity"], 4), "Flags": r["Flags"],
    }
    return "\n".join(lines), index_row


blocks, index, section = [], [], None
for _, r in df.iterrows():
    if r["Type"] != section:
        section = r["Type"]
        blocks.append(f"!{'=' * 78}\n! {str(section).upper()}\n!{'=' * 78}")
    text, row = glazing_object(r)
    blocks.append(text)
    index.append(row)
    if ADD_REVERSED and r["Asymmetric"]:
        text, row = glazing_object(r, reversed_=True)
        blocks.append(text)
        index.append(row)

names = [row["EnergyPlus name"].upper() for row in index]
assert len(names) == len(set(names)), "Duplicate object names (EnergyPlus names are case-insensitive)"
assert max(len(n) for n in names) <= 100, "Object name longer than 100 characters"
assert not any(c in n for n in names for c in ",;!"), "Object name with a character not allowed in IDF"

# %% 5. Write the files ------------------------------------------------------
versions = sorted({float(x[1:]) for x in df["IGDB"] if x.startswith("v") and x[1:].replace(".", "", 1).isdigit()})
version_text = f"IGDB versions v{versions[0]:g} to v{versions[-1]:g}" if versions else "IGDB version unknown"
standards = ", ".join(sorted(df["Precalc_StandardName"].dropna().astype(str).unique())) or "unknown"
header = f"""!{'=' * 78}
! Glazing layers for EnergyPlus - WindowMaterial:Glazing, Optical Data Type = SpectralAverage
!{'=' * 78}
! Data       : International Glazing Database (IGDB), Lawrence Berkeley National Laboratory,
!              read from the Berkeley Lab WINDOW glass library. {len(df)} layers, {version_text}.
!              IGDB license: CC BY-ND 4.0 (https://windows.lbl.gov/igdb-license).
!              This file is derived from the IGDB: keep it for your own use and
!              do not redistribute it.
! Values     : spectral averages pre-calculated by WINDOW ({standards})
! Generated  : {datetime.date.today():%Y-%m-%d}, {len(index)} objects, with build_glazing_library.py
!              (energyplus-tools, https://github.com/GermanRR/energyplus-tools)
!
! Conventions
!  - Name = IGDB data file name. "<name> Rev" = same layer reversed (front <-> back).
!  - Front = face towards the outside in EnergyPlus = front side as stored in the IGDB.
!    "coated side" refers to the object as written (it changes in the Rev copy).
!  - Thickness converted from mm to m. Conductivity, IR transmittance and emissivities
!    as stored in the database.
!  - Laminates and applied films are single layers, as measured.
!  - WARNING lines: switchable glazing states (one record per tint / temperature state),
!    composite or insulating layers (k < 0.15 W/m-K) and opaque layers.
!  - Spectral-average layers: EnergyPlus combines the layers with these averages and
!    derives the angular behaviour from the normal-incidence values.
!{'=' * 78}
"""
OUT_IDF.write_text(header + "\n" + "\n\n".join(blocks) + "\n", encoding="ascii")
idx = pd.DataFrame(index)
idx.to_csv(OUT_INDEX, index=False, encoding="utf-8-sig")
try:
    idx.to_excel(OUT_INDEX.with_suffix(".xlsx"), index=False, freeze_panes=(1, 1))
except ImportError:
    print("openpyxl not installed: index written only as CSV (pip install openpyxl for .xlsx)")

print(f"{OUT_IDF.name}: {len(index)} objects ({OUT_IDF.stat().st_size / 1e6:.1f} MB)")
print(f"{OUT_INDEX.name}: {len(idx)} rows")
print(idx.groupby(["Type", "Reversed"]).size().unstack(fill_value=0).to_string())
