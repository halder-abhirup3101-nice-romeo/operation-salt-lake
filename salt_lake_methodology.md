# Operation Salt Lake — Methodology & Findings
## Wetland Vulnerability Index for the East Kolkata Wetlands (2000–2026)

---

## 1. Research Question

Has the East Kolkata Wetlands (EKW) — a UNESCO-recognized, functionally
critical wastewater-treatment and aquaculture wetland system east of
Kolkata — measurably degraded over the past 26 years, and can this
degradation be quantified using freely available satellite imagery
rather than requiring costly ground survey campaigns?

This positions the study as a methodological companion to Project
Delta: where Delta modeled population displacement following acute
cyclone shocks in the Sundarbans, this project measures the slower,
cumulative ecological degradation of a different Bengal wetland
system, using a different but complementary method (remote-sensing
index construction rather than supervised ML classification).

---

## 2. Study Area

East Kolkata Wetlands, West Bengal, India.
Bounding box used for all analysis: `[88.35, 22.45, 88.55, 22.65]`
(longitude/latitude, WGS84).

---

## 3. Data Sources

| Source | Coverage | Access method |
|---|---|---|
| Landsat Collection 2 Level-2 | 2000–2014 | Microsoft Planetary Computer STAC API |
| Sentinel-2 L2A | 2015–2026 | Microsoft Planetary Computer STAC API |

**Note on source choice:** Google Earth Engine was the originally
planned access method but was abandoned after repeated authentication
failures on the available hardware. Microsoft Planetary Computer was
adopted instead — same underlying satellite programs, token-based
access with no interactive OAuth flow required.

**Why two satellite programs:** Sentinel-2 did not exist before 2015,
so any study spanning 2000–2026 must use Landsat for the earlier
period. This introduces a known methodological complication (see
Section 7, Limitations).

---

## 4. Temporal Sampling Strategy

**Window:** December 1 – February 28/29 of each year (the regional dry
season), for years 2000–2025.

**Rationale:** Water extent and vegetation indices are seasonally
sensitive — a monsoon-season image and a dry-season image of the same
location can look very different even with no long-term change
occurring. Fixing every year's sample to the same season makes
year-to-year comparisons fair (comparing "like to like") rather than
accidentally comparing wet-season data in one year to dry-season data
in another.

**Multi-scene averaging:** For each year, up to 8 scenes meeting a
cloud-cover threshold (<40%) are retrieved and averaged pixel-wise
(using `nanmean`, which ignores missing/cloud-masked pixels rather
than letting them corrupt the average). This was a methodological
correction made after an initial single-scene-per-year approach
produced physically implausible year-to-year swings (see Section 6.1
for the documented before/after comparison — this iteration is kept
in the record deliberately, not hidden).

---

## 5. Indices Computed

Four spectral indices were computed per year, each isolating a
different physical property of the wetland system:

| Index | Formula | Bands used | Measures |
|---|---|---|---|
| **NDWI** | (Green − NIR) / (Green + NIR) | Green, NIR | Water extent |
| **NDVI** | (NIR − Red) / (NIR + Red) | NIR, Red | Vegetation health/density |
| **NDTI** | (Red − Green) / (Red + Green) | Red, Green | Water turbidity (proxy) |
| **NDBI** | (SWIR − NIR) / (SWIR + NIR) | SWIR, NIR | Built-up land / encroachment |

All four are established indices from the remote-sensing literature
(McFeeters 1996 for NDWI; standard vegetation-index formulation for
NDVI; Lacaux et al. 2007 for NDTI; Zha et al. 2003 for NDBI) — not
custom formulas invented for this project.

**Landsat radiometric correction:** Landsat Collection 2 Level-2
surface reflectance values are stored as scaled integers. A standard
scale-and-offset conversion (`value × 0.0000275 − 0.2`) was applied to
convert them to comparable 0–1 reflectance units before computing any
index, so Landsat-era and Sentinel-2-era values are on the same scale.

---

## 6. Data Processing Pipeline (Per Indicator)

1. Query the STAC catalog for the study bounding box, date window, and
   cloud-cover threshold.
2. Retrieve up to 8 matching scenes, sorted by ascending cloud cover.
3. For each scene, extract the required bands, reproject the bounding
   box into the scene's native coordinate reference system (see
   Section 6.2), and compute the index.
4. Trim all per-scene arrays to a common minimum shape (see Section
   6.3) and average them pixel-wise.
5. Save the averaged raster and log the number of scenes successfully
   averaged for that year (full per-year scene counts are retained in
   `_summary.csv` files for auditability).
6. Convert the averaged raster into a single yearly summary statistic
   (see Section 6.4).

### 6.1 — Documented methodological correction: single-scene → multi-scene averaging

An initial version of this pipeline selected only the single
lowest-cloud-cover scene per year. This produced year-to-year swings
that were not physically plausible for a wetland system (e.g. water
extent estimates of 56 ha in one year and 2,006 ha two years later,
using the same methodology). This was diagnosed as single-day sampling
noise — a single overpass can be affected by recent rainfall, tidal
state, or a residual cloud/haze artifact that slipped past the cloud
filter. The pipeline was revised to average 4–8 scenes per year within
the fixed seasonal window, which substantially stabilized the
resulting time series (see Section 8 for before/after comparison on
the water-extent indicator).

### 6.2 — Documented bug: coordinate reference system mismatch

An early version of the pipeline defined the study bounding box in
geographic coordinates (longitude/latitude, EPSG:4326) but attempted
to crop satellite imagery — stored in projected coordinates (UTM,
measured in meters) — using that box directly. This produced a
"0×0 dataset" error, since the two coordinate systems are not
directly comparable. The fix reprojects the bounding box into each
scene's native CRS (via `rasterio.warp.transform_bounds`) before
cropping.

### 6.3 — Documented bug: silent scene-dropping during averaging

A subsequent version of the multi-scene averaging step compared array
shapes exactly before including a scene in the average. Because
different satellite overpasses can produce arrays differing by a
pixel or two even for an identical bounding box (a rounding artifact
of the crop operation), this exact-match check silently discarded
almost every scene, causing the "averaged" result to collapse back to
effectively one scene per year — with no error thrown. This was only
caught by cross-checking the logged scene counts (`_summary.csv`)
against the expected count of ~8, not from any runtime error. The fix
trims every retrieved array to the smallest common shape before
stacking, so no valid scene is discarded over a 1–2 pixel edge
mismatch.

### 6.4 — Per-year summary statistics

- **NDWI:** percentage of valid pixels classified as water (NDWI > 0,
  the standard McFeeters threshold), plus raw hectares (see Section 7
  for a caveat on using hectares vs. percentage across years).
- **NDVI:** mean NDVI value across the scene (a continuous health
  metric, not a binary threshold, since vegetation density is a
  spectrum).
- **NDTI:** mean NDTI value across the scene.
- **NDBI:** percentage of valid pixels classified as built-up
  (NDBI > 0).

---

## 7. Known Limitations (Stated Plainly, Not Minimized)

1. **Sensor transition at 2015.** Landsat (30m resolution) and
   Sentinel-2 (10m resolution) measure the same physical property
   differently. All four indicators show some change in behavior
   around 2015; for NDTI (turbidity) specifically, the post-2015 shift
   is judged more likely to reflect this sensor transition than a real
   water-quality change, and is reported as a limitation rather than a
   finding. For NDBI (encroachment), the underlying upward trend is
   independently corroborated by documented Kolkata urban-expansion
   literature, so the 2015 step is treated as a real trend whose
   sharpness may be partly amplified by the sensor change — not a pure
   artifact.
2. **Total scene footprint area varies slightly year to year**
   (ranging from ~31,900 to ~39,600 hectares across years in the NDWI
   analysis), because the multi-scene trim-to-common-shape step
   (Section 6.3) can produce slightly different final footprints
   depending on which scenes were available that year. For this
   reason, **percentage-based metrics are treated as the primary,
   comparable statistic across years; raw hectare figures are reported
   but are not strictly comparable year-to-year** at the same
   precision.
3. **Ground-truth validation has not been performed.** No field
   survey or independently measured wetland boundary data was used to
   verify the satellite-derived classifications. The indices are
   well-established in the literature but have not been independently
   validated against ground conditions specific to this site.
4. **Dry-season sampling window** reduces seasonal confounding but
   means the study describes dry-season conditions specifically, not
   the wetland's annual average state.
5. **Indicators 5–7 of the originally planned 7-part vulnerability
   framework (land-use classification, governance/policy status,
   socioeconomic/population pressure) were not built as quantitative
   scripts.** These require fundamentally different data sources (land
   classification modeling, government policy documents, census
   data) rather than a new band-formula on the existing satellite
   pipeline, and are documented here as a designed but unimplemented
   extension of the framework — not claimed as complete.

---

## 8. Key Finding: Cross-Indicator Validation of a Documented Cyclone Event

The most methodologically significant result of this study is not any
single indicator's trend, but the **independent agreement of three of
the four indicators on a single anomalous year: 2003.**

- **NDWI (water extent):** 2003 shows 9.05% water-classified area,
  more than double the 26-year average of ~3.5%.
- **NDVI (vegetation health):** 2003 shows the lowest mean NDVI value
  in the 2000–2014 period, with vegetated-land percentage crashing to
  15.8% (vs. a typical 25–40% range).
- **NDBI (built-up land):** 2003 shows built-up land collapsing to
  ~4–5%, the lowest value in the entire series (vs. a typical
  20–35% in the surrounding years).

This pattern — elevated water, depressed vegetation, depressed
built-up-land detection — is exactly the signature one would expect
from **active flood conditions at the time of image capture**: standing
water raises the water index, submerges/damages vegetation, and
obscures or misclassifies built-up surfaces under floodwater.

This is independently corroborated by documented meteorological
history: **Severe Cyclonic Storm BOB 07** made landfall in the
Bay of Bengal region December 11–16, 2003 — directly within this
study's December–February scene collection window for that year
(source: 2003 North Indian Ocean cyclone season records). NDTI
(turbidity) does not show a comparable 2003 anomaly, which is
plausible rather than contradictory: the flood signature manifested
primarily as inundation extent and vegetation damage, not
necessarily as increased sediment load detectable in the dry-season
composite.

**Framing for the paper:** this should be presented as three
independently-computed spectral indices, built from non-overlapping
band combinations, converging on the same real-world event with a
plausible physical mechanism and a documented, dated meteorological
record — not as three separate coincidences. This is a genuine
strength of using multiple complementary indicators rather than a
single metric.

---

## 9. Long-Term Trend: Built-Up Land Encroachment

Built-up land within the study area shows a sustained increase from
approximately 30–35% (2000–2010) to a stable 50–56% (2015–2025). This
is consistent with independently documented Kolkata eastward urban
expansion pressure on the East Kolkata Wetlands — this study's
finding is not novel in direction, but provides a specific,
reproducible, satellite-derived quantification of a trend that is
otherwise usually described only qualitatively.

---

## 10. Composite Wetland Vulnerability Index (WVI) — Version 1

A composite score was constructed by min-max normalizing each of the
4 indicators to 0–1, orienting each so that higher = more vulnerable,
and averaging them with equal (25%) weight. This is the simplest,
most transparent combination method available without a
literature-backed justification for unequal weights, and is presented
as a defensible baseline rather than a claimed "correct" weighting.

**Documented limitation — the 2003 blind spot.** This version treats
water extent monotonically: lower water extent is scored as more
vulnerable (representing long-term wetland shrinkage). This
assumption fails for acute flood events, where a *spike* in water
extent — as occurred in 2003 due to a documented cyclone (Section 8)
— is itself a sign of vulnerability (flood damage), not wetland
health. As a direct result, **2003 scores as the LEAST vulnerable
year in the entire 26-year composite (WVI = 0.42)**, despite being
independently flagged as the single most anomalous, damage-associated
year by three of the four individual indicators (water spike,
vegetation crash, built-up-land crash).

This is reported honestly as a known design limitation of Version 1,
not corrected after the fact by re-tuning the method to match the
expected result — doing so would risk fitting the index to a
pre-decided narrative rather than letting the method's actual behavior
stand. **The individual indicator charts (Section 8, Figures 1–3)
remain the authoritative evidence for the 2003 event; the composite
score is a summary convenience with a known blind spot for acute
flood years, and should not be read as contradicting the individual
indicators.**

## 11. Composite Wetland Vulnerability Index (WVI) — Version 2 (Distance-from-Normal)

A second version addresses the Version 1 limitation by treating water
extent as a "sweet spot" variable rather than a monotonic one:
vulnerability is scored based on **distance from the historical median
water extent**, in either direction, rather than assuming less is
always better. This reflects a more physically accurate model of
wetland health — both drought-driven shrinkage and flood-driven excess
represent departures from normal function.

The other three indicators (vegetation, turbidity, encroachment)
remain monotonic in Version 2, since a "sweet spot" framing does not
apply to them in the same way — less vegetation health, more
turbidity, and more encroachment are still straightforwardly worse
under any reasonable interpretation.

**Both versions are retained and reported side by side** rather than
treating Version 2 as simply replacing Version 1 — this is a
methodological choice under genuine uncertainty (is "less water always
worse" or "distance from normal worse"?), and showing both keeps that
uncertainty visible to the reader rather than presenting one arbitrary
choice as settled fact.


## 12. Next Steps

1. Finalize repository structure and documentation.
2. Prepare manuscript / Zenodo submission, following the Project Delta
   template (DOI, GitHub badge, full reproducible pipeline).
