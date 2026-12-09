# IGDB_Glazing_Library

Python scripts that turn the glass library of **Berkeley Lab WINDOW**, which holds the **International Glazing Database (IGDB)**, into an EnergyPlus library of glazing layers: one `WindowMaterial:Glazing` object (*Optical Data Type = SpectralAverage*) per commercial product, ready to build layer-by-layer window constructions.

**This repository contains code only, no glazing data.** Each user generates the library on their own computer from their own WINDOW installation (see [Data licence](#data-licence-and-redistribution)).

| Script | Step | What it does |
|---|---|---|
| [`export_window_glass.py`](export_window_glass.py) | 1 | Reads WINDOW's database (`w8.mdb`) and exports the tables `Glass`, `GlazingProperties` and `GlazingTypes` to CSV |
| [`build_glazing_library.py`](build_glazing_library.py) | 2 | Checks the data and writes the EnergyPlus library (`.idf`) and a searchable index (`.csv` / `.xlsx`) |
| [`pick_glazing_layers.py`](pick_glazing_layers.py) | 3 | Copies the layers you choose into a small `.idf` to paste into your model |
| [`inspect_window_db.py`](inspect_window_db.py) | optional | Lists the tables and columns of the database, to diagnose an export problem |

**Tested with:** WINDOW 8 database (`DBInfo.DBVersion` = 79) with IGDB records up to version 114; Microsoft Access Driver (\*.mdb, \*.accdb), 64-bit, with Python 3.11 on Windows (step 1); Python 3.13 with pandas 2.2 and 3.1 (steps 2 and 3); EnergyPlus 25.2.0.
**Language:** English (scripts, messages and generated files).

---

## Why

A layer-by-layer window in EnergyPlus needs, for each glass layer, its thickness, conductivity and ten optical properties: solar and visible transmittance, front and back reflectances, and infrared transmittance and emissivities. These values are in the IGDB, but copying them by hand from WINDOW is slow and error-prone:

- Coated layers are asymmetric, and placing the coating on the right face means swapping the front and back properties by hand.
- EnergyPlus ships a dataset of glazing layers (`WindowGlassMaterials.idf`), but it holds about 60 generic glasses from the old WINDOW 4 library, not commercial products.
- WINDOW can write EnergyPlus input for a whole window, but one window at a time.

These scripts build the whole library at once, with every layer checked and documented, so that students and researchers can compare real products in their simulations.

## What it does

1. **Export (step 1).** Reads WINDOW's Access database through the Microsoft Access ODBC driver, read-only, and writes three CSV files:
   - `Glass`: one row per layer, with the integrated optical values that WINDOW pre-calculated from the IGDB spectral data;
   - `GlazingProperties`: IGDB metadata, such as NFRC ID, glazing type, coated side and coating name;
   - `GlazingTypes`: the names of the glazing type IDs.
2. **Build (step 2).**
   - **Data:** joins `Glass` and `GlazingProperties` by the IGDB file name and drops WINDOW's `default` record.
   - **Checks:** missing values; thickness and conductivity > 0; values within 0–1; emissivities strictly between 0 and 1; T + R ≤ 1 on both faces; T_IR + ε ≤ 1; and equal front and back transmittance, since EnergyPlus accepts a single transmittance. Layers that fail a check are skipped and listed.
   - **Warnings:** written in the IDF and in the index for:
     - **switchable glazing states** (thermochromic types and electrochromic products), with one record per tint or temperature state;
     - **composite or insulating layers** with k < 0.15 W/m·K, such as aerogel layers or whole insulating units entered as a single layer;
     - **opaque layers** with T_vis < 0.01.
   - **Reversed copies:** for every **asymmetric layer**, a second object named `<name> Rev` swaps the front and back reflectances and emissivities, to put the coating on the other face. A layer counts as asymmetric when front and back differ by more than 0.005.
   - **Units and text:** thickness is converted from mm to m; names are the IGDB file names, which are unique, also without case; comments are plain ASCII.
3. **Pick (step 3).** The complete library holds about 12,000 objects. EnergyPlus reads them without errors, but spends about 30 s on input processing, compared with 0.1 s for the few layers a model uses. The pick script copies only the layers you need.

### Orientation of the layers

In EnergyPlus the **front** of a layer faces the outside. Each layer is written as stored in the IGDB (front = IGDB front side), and the comment line states its coated side. For example, a low-e layer stored with the coating on its **back** face:

| Position in the construction | Object to use | Coating on |
|---|---|---|
| Outer pane | `<name>` | face 2 |
| Inner pane of a double glazing | `<name> Rev` | face 3 |

Manufacturers do not all store their coatings on the same side, so always check the `coated side` comment or the *Coated side* column of the index.

## Requirements

- **Step 1:** Windows, Berkeley Lab WINDOW with an up-to-date glass library, and the **Microsoft Access ODBC driver** with the same bitness as Python. If `pyodbc.drivers()` lists no Access driver, install Microsoft's free *Access Database Engine* redistributable (64-bit for 64-bit Python).
- **Steps 2 and 3:** any OS.

```bash
pip install pyodbc pandas openpyxl
```

## Usage

1. **Bring WINDOW's glass library up to date** with the latest IGDB, and close WINDOW.
2. **Copy the database** (`w8.mdb`) to a working folder. With a default installation, WINDOW 7 keeps it in `C:\Users\Public\LBNL\WINDOW7`; look in the equivalent folder of your version. The scripts only read it, but working on a copy keeps WINDOW's own file untouched.
3. Open each script in VS Code, edit its **Settings** cell (the first `# %%` cell), and run it as a whole (*Run Python File*) or cell by cell (*Run Cell*):
   - `export_window_glass.py`: set `DB_PATH` to the copy. The CSV files are written to `window_export/`, next to it.
   - `build_glazing_library.py`: set `EXPORT_DIR` to that folder. It writes `IGDB_glazing_layers.idf` and `IGDB_glazing_layers_index.csv` / `.xlsx`.
   - Open the index in Excel, filter by manufacturer, type, T_sol, T_vis or emissivity, and note the **EnergyPlus name** of the layers you want.
   - `pick_glazing_layers.py`: set `LIBRARY` and the list `NAMES`. It writes `selected_glazing_layers.idf`.
4. Paste the selected layers into your model and use their names in `Construction` objects, together with `WindowMaterial:Gas` layers.

## Settings

| Script | Setting | Default | Description |
|---|---|---|---|
| `export_window_glass.py` | `DB_PATH` | `C:\temp\w8_copy.mdb` | Copy of WINDOW's database |
| | `OUT_DIR` | `window_export/` next to the database | Output folder |
| `build_glazing_library.py` | `EXPORT_DIR` | `C:\temp\window_export` | Folder with the CSV files of step 1; the outputs are written there |
| | `ADD_REVERSED` | `True` | Add the `Rev` copy of asymmetric layers |
| | `ASYM_TOL` | `0.005` | Front/back difference (reflectance or emissivity) above which a layer is asymmetric |
| | `INCLUDE_TYPES` | `None` (all) | Set of glazing types to keep, with the names of the *Type* column of the index |
| | `EXCLUDE_FLAGGED` | `False` | Leave out switchable states and composite or insulating layers |
| | `GLAZING_TYPES` | see script | Type names used only if `glazing_types.csv` is missing |
| `pick_glazing_layers.py` | `LIBRARY` | `C:\temp\window_export\IGDB_glazing_layers.idf` | Library built in step 2 |
| | `NAMES` | example list | EnergyPlus names of the layers to copy (case-insensitive) |

## Output

Every object carries two comment lines with the product, manufacturer, NFRC ID, IGDB version, glazing type and coated side, plus a `WARNING` line when it applies. Example with an invented layer, from the test fixture:

```
! Test Low-e 6mm | Test Maker
! NFRC 9002 | IGDB v2.0 | Coated | coated side: Back | Test Coat
WindowMaterial:Glazing,
  TEST_LOWE_6.DAT,           !- Name
  SpectralAverage,           !- Optical Data Type
  ,                          !- Window Glass Spectral Data Set Name
  0.006,                     !- Thickness {m}
  0.40000,                   !- Solar Transmittance at Normal Incidence
  0.30000,                   !- Front Side Solar Reflectance at Normal Incidence
  0.35000,                   !- Back Side Solar Reflectance at Normal Incidence
  0.70000,                   !- Visible Transmittance at Normal Incidence
  0.06000,                   !- Front Side Visible Reflectance at Normal Incidence
  0.05000,                   !- Back Side Visible Reflectance at Normal Incidence
  0.00000,                   !- Infrared Transmittance at Normal Incidence
  0.84000,                   !- Front Side Infrared Hemispherical Emissivity
  0.03000,                   !- Back Side Infrared Hemispherical Emissivity
  1;                         !- Conductivity {W/m-K}
```

The index (`.csv` / `.xlsx`) has one row per object, with the columns: *EnergyPlus name, Reversed, IGDB file, Product, Manufacturer, Type, Coated side (this object), NFRC ID, IGDB version, Thickness mm, Tsol, Rsol front, Rsol back, Tvis, Rvis front, Rvis back, Emis front, Emis back, Conductivity W/m-K, Flags*.

## Validation

With a WINDOW 8 database holding 6,670 IGDB layers:

- **Source of the values.** The values of `Glass` are identical to the `Precalc_*` columns of `GlazingProperties` for all 6,670 layers. These are spectral averages calculated by WINDOW with the `W5_NFRC_2003` standard.
- **Checks.** No layer failed the checks. The library has 12,196 objects: 6,670 layers plus 5,526 reversed copies. 63 layers carry warnings:
  - 53 switchable states;
  - 7 composite or insulating layers;
  - 8 opaque layers.

  Some layers carry more than one warning.
- **Whole library in EnergyPlus 25.2.0.** The library loaded in a test model ran with 0 severe errors.
- **Single clear 3 mm (`CLEAR_3.DAT`) against WINDOW's own result for the same glazing:**

  | | U (W/m²K) | SHGC | T_vis |
  |---|---|---|---|
  | WINDOW (glazing system *Single Clear*) | 5.913 | 0.861 | 0.899 |
  | EnergyPlus with the generated layer | 5.904 | 0.859 | 0.899 |

  The EnergyPlus values come from the *Exterior Fenestration* table of the *Envelope Summary*. The U-values are winter values.
- **Double low-e glazing:** `SB72 Starphire_10.VTA` + 12.7 mm air + `CLEAR_6.DAT`, against the reversed copy on the inner pane. With the coating on face 2, SHGC = 0.282; on face 3, SHGC = 0.327. U = 1.596 W/m²K in both cases. This is the expected physical behaviour, and it confirms that the reversed copies are correct.

## Limitations

- **Spectral averages.** EnergyPlus combines the layers with their averaged properties rather than wavelength by wavelength, and derives the angular behaviour from the normal-incidence values. The error is expected to grow with combinations of spectrally selective layers, such as low-e or solar-control coatings on tinted glass. It has not yet been quantified against WINDOW's spectral calculation of multi-layer systems.
- **Integration standard.** The averages are WINDOW's (`W5_NFRC_2003`), not the values EnergyPlus would integrate from the same spectral data with its own default solar and visible spectra. This difference has not been quantified.
- **Switchable glazing.** Thermochromic and electrochromic products appear as one layer per state. Switching between states needs the corresponding EnergyPlus objects, such as `WindowMaterial:GlazingGroup:Thermochromic` or a switchable-glazing shading control, which the library does not create.
- **Composite layers.** Laminates and applied films are single layers, as measured. Layers flagged as composite or insulating may be whole insulating units: do not stack them with other layers.
- **Infrared transmittance.** It is 0 for every record of the tested database, also for thin polymer films. The value is kept as stored.
- **Specular glazing only.** Shading materials and diffusing layers (the CGDB) are not exported.
- **WINDOW versions.** Only the WINDOW 8 database has been tested. Other versions may store the tables differently. `inspect_window_db.py` shows their structure.
- **Glazing type names.** If `glazing_types.csv` is missing, the names of types 3, 5, 6 and 10 are inferred from their records.

## Data licence and redistribution

- **Code:** [Apache License 2.0](../LICENSE).
- **Data: not included.** The glazing data belong to the **International Glazing Database (IGDB)**, © The Regents of the University of California, through Lawrence Berkeley National Laboratory. They are licensed under [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/) (see the [IGDB license](https://windows.lbl.gov/igdb-license)). CC BY-ND allows sharing the material unchanged, but **not sharing adapted material**. The files that these scripts generate (CSV, IDF, index) are derived from the IGDB:
  - generate them on your own computer and use them for your own work;
  - **do not commit them to this or any public repository**; the `.gitignore` of this folder excludes them;
  - to share a generated library, ask LBNL for permission first.
- **No affiliation.** This tool is not affiliated with or endorsed by Lawrence Berkeley National Laboratory. WINDOW, Optics and the IGDB are distributed by LBNL under their own licences.

## Tests

The tests use an invented three-layer fixture, so they contain no IGDB data, and run without WINDOW or EnergyPlus:

```bash
pip install pandas openpyxl pytest
pytest igdb_glazing_library/tests
```

`export_window_glass.py` and `inspect_window_db.py` need WINDOW's database and the Access driver, so the tests only compile them.

## Related work

- **EnergyPlus `datasets/WindowGlassMaterials.idf`:** generic glazing layers from the WINDOW 4 library, with spectral-average values.
- **WINDOW's EnergyPlus export:** writes the input for a complete window from WINDOW's window library.
- **[pyWinCalc](https://github.com/LBNL-ETA/pyWinCalc) (LBNL):** calculates glazing-system optical and thermal properties from spectral data, following NFRC or ISO standards.
