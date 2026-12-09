# energyplus-tools

Python tools that make **EnergyPlus** building energy simulations easier to prepare and to check. They were developed at the University of Navarra (School of Architecture) for teaching and research in building energy simulation.

| Tool | What it does |
|---|---|
| [`igdb_glazing_library`](igdb_glazing_library/) | Builds an EnergyPlus library of glazing layers (`WindowMaterial:Glazing`) from the International Glazing Database (IGDB) in Berkeley Lab WINDOW, with checks, warnings, reversed copies of coated layers and a searchable index |
<!-- Add a row for each new tool. -->

Each tool has its own folder, with a `README.md` that explains what it does, how to use it, how it was validated and its limitations.

**Tested with:** EnergyPlus 25.2.0. See each tool for its other requirements.
**Language:** English (code, messages and generated files).

---

## Third-party data

This repository contains **code only**. Some tools read data that belong to third parties and are distributed under their own licences, such as the IGDB (CC BY-ND 4.0). Each user generates those files on their own computer. The files are not stored here and should not be redistributed. See the *Data licence* section of each tool.

## Tests

Each tool includes tests that run without EnergyPlus or third-party data:

```bash
pip install pandas openpyxl pytest
pytest igdb_glazing_library/tests
```

## Citation

If you use these tools in research or teaching, please cite them. Use **"Cite this repository"** on the GitHub page, or see [`CITATION.cff`](CITATION.cff). Please also cite the data sources each tool relies on, such as the IGDB.

## License

Code: [Apache License 2.0](LICENSE). Third-party data are not covered by this licence; see above.

## Author

Germán Ramos Ruiz, Universidad de Navarra, School of Architecture, Department of Building Construction, Services and Structures. ORCID: [0000-0002-6585-2197](https://orcid.org/0000-0002-6585-2197)

AI Development Assistant: Claude Opus 5.5 (Anthropic) — Assisted in the development, implementation, and refinement of this project’s codebase.
