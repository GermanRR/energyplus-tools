"""Tests of build_glazing_library.py and pick_glazing_layers.py.

They use a small invented fixture (no IGDB data is stored in this repository)
and run the scripts as they are, replacing only their settings lines.

    pip install pandas openpyxl pytest
    pytest igdb_glazing_library/tests
"""
import py_compile
import re
from pathlib import Path

import pandas as pd
import pytest

TOOL = Path(__file__).resolve().parents[1]

GLASS_COLUMNS = ["ID", "Name", "Source", "Thickness", "Tsol", "Rsol1", "Rsol2", "Tvis", "Rvis1", "Rvis2",
                 "Tir", "emis1", "emis2", "Conductivity", "Manufacturer", "ProductName", "Tsol2", "Tvis2"]
GLASS_ROWS = [
    # WINDOW's default record: must be ignored
    [-1, "default", "User", 3.0, .83, .07, .07, .90, .08, .08, 0, .84, .84, .9, "Generic", "", .83, .90],
    # symmetric clear glass
    [1, "TEST_CLEAR_4.DAT", "IGDB v1.0", 4.0, .82, .075, .076, .89, .080, .081, 0, .84, .84, 1.0,
     "Test Maker", "Test Clear 4mm®", .82, .89],
    # low-e coating on the back face: asymmetric, gets a reversed copy
    [2, "TEST_LOWE_6.DAT", "IGDB v2.0", 6.0, .40, .30, .35, .70, .06, .05, 0, .84, .03, 1.0,
     "Test Maker", "Test Low-e 6mm", .40, .70],
    # thermochromic state: flagged as switchable
    [3, "TEST_THERMO_40.DAT", "IGDB v3.0", 7.0, .41, .10, .12, .50, .09, .10, 0, .84, .84, 1.0,
     "Test Lab", "Test Thermochromic 40C", .41, .50],
    # physically impossible (T + R > 1): must be skipped
    [4, "TEST_BAD.DAT", "IGDB v3.0", 4.0, .90, .20, .20, .90, .08, .08, 0, .84, .84, 1.0,
     "Test Maker", "Test Bad", .90, .90],
]
PROPS = pd.DataFrame({
    "FileName": ["TEST_CLEAR_4.DAT", "TEST_LOWE_6.DAT", "TEST_THERMO_40.DAT", "TEST_BAD.DAT"],
    "NFRC_ID": [9001, 9002, 9003, 9004],
    "GlazingTypeID": [2, 3, 10, 2],
    "Coated_Side": ["Neither", "Back", "Neither", "Neither"],
    "Coating_Name": ["N/A", "Test Coat", "N/A", "N/A"],
    "Precalc_StandardName": ["W5_NFRC_2003"] * 4,
})
TYPES = pd.DataFrame({"ID": [1, 2, 3, 5, 6, 10],
                      "Type": ["Unknown", "Monolithic", "Coated", "Applied Film", "Laminate", "Thermochromic"]})


def write_fixture(folder, with_types=True):
    pd.DataFrame(GLASS_ROWS, columns=GLASS_COLUMNS).to_csv(folder / "glass.csv", index=False, encoding="utf-8-sig")
    PROPS.to_csv(folder / "glazing_properties.csv", index=False, encoding="utf-8-sig")
    if with_types:
        TYPES.to_csv(folder / "glazing_types.csv", index=False, encoding="utf-8-sig")


def run_script(name, settings):
    """Execute a script of the tool after replacing some of its settings lines."""
    code = (TOOL / name).read_text(encoding="utf-8")
    for pattern, line in settings.items():
        code, n = re.subn(pattern, lambda _m: line, code, count=1, flags=re.M)
        assert n == 1, f"setting not found in {name}: {pattern}"
    exec(compile(code, str(TOOL / name), "exec"), {"__name__": "__test__"})


def build(folder, **extra):
    settings = {r"^EXPORT_DIR = .*$": f'EXPORT_DIR = Path(r"{folder}")'}
    settings.update({rf"^{k} = .*$": f"{k} = {v}" for k, v in extra.items()})
    run_script("build_glazing_library.py", settings)
    return parse_idf(folder / "IGDB_glazing_layers.idf")


def parse_idf(path):
    """{name: (comment lines, [field values])} of every WindowMaterial:Glazing object."""
    objects = {}
    for block in path.read_text(encoding="ascii").split("\n\n"):
        lines = block.splitlines()
        if "WindowMaterial:Glazing," not in lines:
            continue
        start = lines.index("WindowMaterial:Glazing,")
        values = [ln.split("!-")[0].strip().rstrip(",;") for ln in lines[start + 1:]]
        objects[values[0]] = (lines[:start], values)
    return objects


@pytest.fixture
def library(tmp_path):
    write_fixture(tmp_path)
    return tmp_path, build(tmp_path)


def test_objects_written(library):
    _, objects = library
    assert set(objects) == {"TEST_CLEAR_4.DAT", "TEST_LOWE_6.DAT", "TEST_LOWE_6.DAT Rev",
                            "TEST_THERMO_40.DAT", "TEST_THERMO_40.DAT Rev"}


def test_field_values_and_units(library):
    _, objects = library
    v = objects["TEST_LOWE_6.DAT"][1]
    assert v[1] == "SpectralAverage" and v[2] == ""
    assert float(v[3]) == pytest.approx(0.006)                      # mm -> m
    assert [float(x) for x in v[4:14]] == pytest.approx([.40, .30, .35, .70, .06, .05, 0, .84, .03, 1.0])


def test_reversed_copy_swaps_front_and_back(library):
    _, objects = library
    v = [float(x) for x in objects["TEST_LOWE_6.DAT"][1][3:]]
    r = [float(x) for x in objects["TEST_LOWE_6.DAT Rev"][1][3:]]
    # thickness, Tsol, Rf, Rb, Tvis, Rfv, Rbv, Tir, ef, eb, k
    assert r == pytest.approx([v[0], v[1], v[3], v[2], v[4], v[6], v[5], v[7], v[9], v[8], v[10]])
    comments = "\n".join(objects["TEST_LOWE_6.DAT Rev"][0])
    assert "coated side: Front" in comments and "Reversed copy" in comments


def test_flags_and_metadata(library):
    _, objects = library
    assert any("WARNING: switchable glazing state" in c for c in objects["TEST_THERMO_40.DAT"][0])
    clear = "\n".join(objects["TEST_CLEAR_4.DAT"][0])
    assert "NFRC 9001" in clear and "Monolithic" in clear and "(R)" in clear   # ASCII comments


def test_index_matches_library(library):
    folder, objects = library
    idx = pd.read_csv(folder / "IGDB_glazing_layers_index.csv", encoding="utf-8-sig")
    assert set(idx["EnergyPlus name"]) == set(objects)
    try:
        import openpyxl  # noqa: F401  (the .xlsx index is optional)
        assert (folder / "IGDB_glazing_layers_index.xlsx").is_file()
    except ImportError:
        pass
    header = (folder / "IGDB_glazing_layers.idf").read_text(encoding="ascii")[:1500]
    assert "CC BY-ND 4.0" in header and "W5_NFRC_2003" in header


def test_options(tmp_path):
    write_fixture(tmp_path)
    objects = build(tmp_path, INCLUDE_TYPES='{"Monolithic"}', ADD_REVERSED="False")
    assert set(objects) == {"TEST_CLEAR_4.DAT"}
    objects = build(tmp_path, EXCLUDE_FLAGGED="True")
    assert not any(n.startswith("TEST_THERMO") for n in objects)


def test_fallback_type_names(tmp_path):
    write_fixture(tmp_path, with_types=False)
    objects = build(tmp_path)
    assert "Coated" in "\n".join(objects["TEST_LOWE_6.DAT"][0])


def test_pick_layers(library):
    folder, _ = library
    run_script("pick_glazing_layers.py", {
        r"^LIBRARY = .*$": f'LIBRARY = Path(r"{folder / "IGDB_glazing_layers.idf"}")',
        r"^NAMES = \[[^\]]*\]": 'NAMES = ["test_lowe_6.dat rev", "NOT_IN_LIBRARY"]',
    })
    picked = parse_idf(folder / "selected_glazing_layers.idf")
    assert set(picked) == {"TEST_LOWE_6.DAT Rev"}


@pytest.mark.parametrize("name", ["inspect_window_db.py", "export_window_glass.py"])
def test_database_scripts_compile(name, tmp_path):
    # They need WINDOW's Access database and driver, so here they are only compiled.
    py_compile.compile(str(TOOL / name), cfile=str(tmp_path / "x.pyc"), doraise=True)
