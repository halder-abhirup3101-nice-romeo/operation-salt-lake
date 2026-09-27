
# Operation Salt Lake
### A Multi-Indicator Remote-Sensing Assessment of Wetland Vulnerability in the East Kolkata Wetlands (2000–2026)

**Author:** Abhirup Halder

This repository contains the full data pipeline, analysis, and paper for a
26-year satellite-based study of the East Kolkata Wetlands (EKW), tracking
water extent, vegetation health, water turbidity, and built-up encroachment
using freely available Landsat and Sentinel-2 imagery.

This work is a methodological companion to [Project Delta](#) — a published
ML study on post-cyclone displacement in the Sundarbans — extending the same
underlying research focus (structural vulnerability and shock propagation in
Bengal's ecological systems) to a wetland degradation context.

---

## Key Finding

Three of four independently-computed spectral indices (water extent,
vegetation health, built-up land) converge on 2003 as an anomalous year,
consistent with a documented cyclone — **Severe Cyclonic Storm BOB 07**,
which made landfall in the Bay of Bengal region December 11–16, 2003,
directly within this study's scene-collection window. See the full paper
for details.

---

## Repository Structure

```
operation_saltlake/
│
├── scripts/        # All Python pipeline code, in pipeline order
├── data/            # Raw averaged satellite GeoTIFFs (large files — see note below)
├── results/         # Final CSVs and charts — the actual findings
├── summaries/       # Per-indicator scene-count logs (data quality audit trail)
├── docs/            # Methodology, debugging log, and the full paper
└── README.md
```

**Note on `data/`:** raw GeoTIFFs can be large. If this repository excludes
them for size reasons, the full pipeline in `scripts/` can regenerate them
from scratch using the same public data sources (see below).

---

## Reproducing This Work

1. Install dependencies:
   ```
   pip install pystac-client planetary-computer rasterio numpy matplotlib pandas
   ```
2. Run the pipeline scripts in `scripts/`, in numbered order (01 → 12).
   Each script's docstring explains what it does and why.
3. Full methodology, including every bug encountered and how it was fixed,
   is documented in `docs/DEBUGGING_LOG.md` and `docs/salt_lake_methodology.md`.

Data is accessed via [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/),
a free, public STAC API — no paid access or special credentials required
beyond an optional free API key for higher rate limits.

---

## The Paper

The full paper is in `docs/` as both Markdown and LaTeX (Overleaf-ready)
source, covering:

- Study design and data sources
- All four spectral indices and their formulas
- Three documented methodological corrections made during development
- The cross-validated 2003 cyclone finding
- A composite Wetland Vulnerability Index (WVI), presented in two versions
  reflecting a genuine methodological choice in scoring water extent
- Honestly stated limitations, including sensor-transition effects and an
  unattributed 2016–2020 vegetation pattern

---

## Why the Debugging Log Is Included

This repository deliberately includes a full log of every significant bug
encountered during development (`docs/DEBUGGING_LOG.md`) — including two
that were silent (no error thrown) and only caught by manually auditing
results against physical plausibility. This is included because a working
pipeline with no visible history of problems is less credible than one that
shows real iteration; remote-sensing pipelines built on public satellite
data essentially never work correctly on the first attempt, and documenting
that process honestly is part of this project's methodology, not an
embarrassment to hide.

---

## Citation

If you use this work, please cite:

```
Halder, A. (2026). A Multi-Indicator Remote-Sensing Assessment of Wetland
Vulnerability in the East Kolkata Wetlands (2000–2026). [DOI to be added
upon Zenodo release]
```

## License

[To be finalized — matching Project Delta's license]
